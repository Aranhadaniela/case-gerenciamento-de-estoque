"""Testes com PostgreSQL (somente o banco *_teste; ver conftest.py)."""
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, insert, select
from sqlalchemy.exc import IntegrityError

from app.esquemas.parametros import Parametros
from app.modelos import (AcaoEstoqueParadoModelo, CompraModelo, EstoqueDiarioModelo, SkuModelo,
                         VendaModelo)
from app.repositorios import acoes_repo, parametros_repo
from app.servicos import carga_dados, parametros_servico
from scripts.gerar_exemplo import PASTA_PADRAO
from tests.auxiliares import conteudos_validos
from tests.test_parametros import BASE


def contar(sessao, modelo):
    return sessao.scalar(select(func.count()).select_from(modelo))


def test_carga_valida_grava_tudo(sessao, escopo):
    r = carga_dados.carregar(conteudos_validos(), sessao, escopo.conjunto_id)
    assert r.ok and r.erros == []
    assert r.linhas_gravadas == {"fornecedores": 1, "skus": 2, "vendas": 1, "estoque": 2, "compras": 1}
    assert contar(sessao, SkuModelo) == 2
    venda = sessao.scalars(select(VendaModelo)).one()
    assert venda.data == date(2025, 1, 2) and venda.receita == Decimal("15.0000")


def test_carga_converte_caixa_e_guarda_original(sessao, escopo):
    c = conteudos_validos(compras=[("P1", "F1", "B", "2025-01-01", "", 2, "cx 12 un")])
    carga_dados.carregar(c, sessao, escopo.conjunto_id)
    compra = sessao.scalars(select(CompraModelo)).one()
    assert (compra.quantidade, compra.quantidade_original, compra.unidade_original) == (24, 2, "cx 12 un")
    assert compra.data_recebimento is None  # pedido em aberto


def test_estoque_guarda_a_origem_do_dado(sessao, escopo):
    c = conteudos_validos(estoque=[("A", "2025-01-01", 10)], vendas=[("A", "2025-01-02", 3, "9")])
    carga_dados.carregar(c, sessao, escopo.conjunto_id)
    origens = dict(sessao.execute(select(EstoqueDiarioModelo.data, EstoqueDiarioModelo.origem)).all())
    assert origens == {date(2025, 1, 1): "lido", date(2025, 1, 2): "calculado"}


def test_carga_com_erro_nao_altera_o_banco(sessao, escopo):
    carga_dados.carregar(conteudos_validos(), sessao, escopo.conjunto_id)
    ruim = conteudos_validos(vendas=[("Z", "2025-01-02", 1, "1")])
    r = carga_dados.carregar(ruim, sessao, escopo.conjunto_id)
    assert not r.ok and r.erros[0].motivo == "SKU fora do cadastro"
    assert contar(sessao, VendaModelo) == 1 and contar(sessao, SkuModelo) == 2


def test_falha_na_gravacao_desfaz_tudo(sessao, escopo, monkeypatch):
    carga_dados.carregar(conteudos_validos(), sessao, escopo.conjunto_id)
    original = carga_dados.dados_repo._para_registros

    def quebra_nas_vendas(df):
        if "unidades_vendidas" in df.columns:
            raise RuntimeError("falha simulada")
        return original(df)

    monkeypatch.setattr(carga_dados.dados_repo, "_para_registros", quebra_nas_vendas)
    novo = conteudos_validos(skus=[("A", "m", "d", "c", "ativo", "1", "2", "F1", "un", 1)])
    with pytest.raises(RuntimeError):
        carga_dados.carregar(novo, sessao, escopo.conjunto_id)
    assert contar(sessao, SkuModelo) == 2  # o cadastro antigo continua lá


def test_nova_carga_substitui_a_anterior(sessao, escopo):
    carga_dados.carregar(conteudos_validos(), sessao, escopo.conjunto_id)
    carga_dados.carregar(conteudos_validos(vendas=[("A", "2025-01-02", 9, "45"), ("A", "2025-01-01", 1, "5")]),
                         sessao, escopo.conjunto_id)
    assert contar(sessao, VendaModelo) == 2


def test_carga_nao_apaga_parametros_campanhas_nem_acoes(sessao, escopo):
    parametros_servico.salvar(sessao, escopo.espaco_id, Parametros.model_validate(BASE))
    acoes_repo.salvar_acao(sessao, escopo.espaco_id, "A", "em_analise", "obs")
    sessao.commit()
    carga_dados.carregar(conteudos_validos(), sessao, escopo.conjunto_id)
    # a ação continua mesmo que o SKU suma na carga seguinte (sem chave estrangeira)
    carga_dados.carregar(conteudos_validos(skus=[("B", "m", "d", "c", "ativo", "1", "2", "F1", "un", 1)],
                                           vendas=[], estoque=[("B", "2025-01-01", 1)], compras=[]), sessao, escopo.conjunto_id)
    assert parametros_repo.obter_parametros(sessao, escopo.espaco_id).orcamento_90_dias == 1000
    assert len(parametros_repo.obter_parametros(sessao, escopo.espaco_id).campanhas) == 1
    assert acoes_repo.listar_acoes(sessao, escopo.espaco_id)["A"].status == "em_analise"


def test_banco_recusa_venda_repetida_para_o_mesmo_sku_e_dia(sessao, escopo):
    carga_dados.carregar(conteudos_validos(), sessao, escopo.conjunto_id)
    with pytest.raises(IntegrityError):
        sessao.execute(insert(VendaModelo).values(conjunto_id=escopo.conjunto_id, sku="A", data=date(2025, 1, 2), unidades_vendidas=1, receita=1))
    sessao.rollback()


def test_banco_recusa_sku_inexistente(sessao, escopo):
    with pytest.raises(IntegrityError):
        sessao.execute(insert(VendaModelo).values(conjunto_id=escopo.conjunto_id, sku="Z", data=date(2025, 1, 2), unidades_vendidas=1, receita=1))
    sessao.rollback()


def test_parametros_ida_e_volta_e_substituicao_de_campanhas(sessao, escopo):
    assert parametros_servico.obter(sessao, escopo.espaco_id) is None
    parametros_servico.salvar(sessao, escopo.espaco_id, Parametros.model_validate(BASE))
    lido = parametros_servico.obter(sessao, escopo.espaco_id)
    assert lido.nivel_servico.B == 0.95 and lido.campanhas[0].inicio == date(2025, 1, 1)
    novo = {**BASE, "orcamento_90_dias": 2500, "campanhas": []}
    parametros_servico.salvar(sessao, escopo.espaco_id, Parametros.model_validate(novo))
    lido = parametros_servico.obter(sessao, escopo.espaco_id)
    assert lido.orcamento_90_dias == 2500 and lido.campanhas == []


def test_acao_e_atualizada_sem_duplicar(sessao, escopo):
    acoes_repo.salvar_acao(sessao, escopo.espaco_id, "A", "pendente")
    acoes_repo.salvar_acao(sessao, escopo.espaco_id, "A", "decidido", "liquidar")
    sessao.commit()
    assert contar(sessao, AcaoEstoqueParadoModelo) == 1
    assert acoes_repo.listar_acoes(sessao, escopo.espaco_id)["A"].observacao == "liquidar"


def test_dados_de_exemplo_carregam_no_banco(sessao, escopo):
    conteudos = {p.name: p.read_bytes() for p in PASTA_PADRAO.glob("*.csv")}
    r = carga_dados.carregar(conteudos, sessao, escopo.conjunto_id)
    assert r.ok and r.linhas_gravadas["skus"] == 30
    assert r.linhas_gravadas["estoque"] > r.linhas_gravadas["vendas"] * 0.5
