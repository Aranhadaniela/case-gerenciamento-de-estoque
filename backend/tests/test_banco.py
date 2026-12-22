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
from scripts.carregar_dados import executar
from scripts.gerar_exemplo import PASTA_PADRAO
from tests.auxiliares import conteudos_validos
from tests.test_parametros import BASE


def contar(sessao, modelo):
    return sessao.scalar(select(func.count()).select_from(modelo))


def test_carga_valida_grava_tudo(sessao):
    r = carga_dados.carregar(conteudos_validos(), sessao)
    assert r.ok and r.erros == []
    assert r.linhas_gravadas == {"fornecedores": 1, "skus": 2, "vendas": 1, "estoque": 2, "compras": 1}
    assert contar(sessao, SkuModelo) == 2
    venda = sessao.scalars(select(VendaModelo)).one()
    assert venda.data == date(2025, 1, 2) and venda.receita == Decimal("15.0000")


def test_carga_converte_caixa_e_guarda_original(sessao):
    c = conteudos_validos(compras=[("P1", "F1", "B", "2025-01-01", "", 2, "cx 12 un")])
    carga_dados.carregar(c, sessao)
    compra = sessao.scalars(select(CompraModelo)).one()
    assert (compra.quantidade, compra.quantidade_original, compra.unidade_original) == (24, 2, "cx 12 un")
    assert compra.data_recebimento is None  # pedido em aberto


def test_estoque_guarda_a_origem_do_dado(sessao):
    c = conteudos_validos(estoque=[("A", "2025-01-01", 10)], vendas=[("A", "2025-01-02", 3, "9")])
    carga_dados.carregar(c, sessao)
    origens = dict(sessao.execute(select(EstoqueDiarioModelo.data, EstoqueDiarioModelo.origem)).all())
    assert origens == {date(2025, 1, 1): "lido", date(2025, 1, 2): "calculado"}


def test_carga_com_erro_nao_altera_o_banco(sessao):
    carga_dados.carregar(conteudos_validos(), sessao)
    ruim = conteudos_validos(vendas=[("Z", "2025-01-02", 1, "1")])
    r = carga_dados.carregar(ruim, sessao)
    assert not r.ok and r.erros[0].motivo == "SKU fora do cadastro"
    assert contar(sessao, VendaModelo) == 1 and contar(sessao, SkuModelo) == 2


def test_falha_na_gravacao_desfaz_tudo(sessao, monkeypatch):
    carga_dados.carregar(conteudos_validos(), sessao)
    original = carga_dados.dados_repo._para_registros

    def quebra_nas_vendas(df):
        if "unidades_vendidas" in df.columns:
            raise RuntimeError("falha simulada")
        return original(df)

    monkeypatch.setattr(carga_dados.dados_repo, "_para_registros", quebra_nas_vendas)
    novo = conteudos_validos(skus=[("A", "m", "d", "c", "ativo", "1", "2", "F1", "un", 1)])
    with pytest.raises(RuntimeError):
        carga_dados.carregar(novo, sessao)
    assert contar(sessao, SkuModelo) == 2  # o cadastro antigo continua lá


def test_nova_carga_substitui_a_anterior(sessao):
    carga_dados.carregar(conteudos_validos(), sessao)
    carga_dados.carregar(conteudos_validos(vendas=[("A", "2025-01-02", 9, "45"), ("A", "2025-01-01", 1, "5")]),
                         sessao)
    assert contar(sessao, VendaModelo) == 2


def test_carga_nao_apaga_parametros_campanhas_nem_acoes(sessao):
    parametros_servico.salvar(sessao, Parametros.model_validate(BASE))
    acoes_repo.salvar_acao(sessao, "A", "em_analise", "obs")
    sessao.commit()
    carga_dados.carregar(conteudos_validos(), sessao)
    # a ação continua mesmo que o SKU suma na carga seguinte (sem chave estrangeira)
    carga_dados.carregar(conteudos_validos(skus=[("B", "m", "d", "c", "ativo", "1", "2", "F1", "un", 1)],
                                           vendas=[], estoque=[("B", "2025-01-01", 1)], compras=[]), sessao)
    assert parametros_repo.obter_parametros(sessao).orcamento_90_dias == 1000
    assert len(parametros_repo.obter_parametros(sessao).campanhas) == 1
    assert acoes_repo.listar_acoes(sessao)["A"].status == "em_analise"


def test_banco_recusa_venda_repetida_para_o_mesmo_sku_e_dia(sessao):
    carga_dados.carregar(conteudos_validos(), sessao)
    with pytest.raises(IntegrityError):
        sessao.execute(insert(VendaModelo).values(sku="A", data=date(2025, 1, 2), unidades_vendidas=1, receita=1))
    sessao.rollback()


def test_banco_recusa_sku_inexistente(sessao):
    with pytest.raises(IntegrityError):
        sessao.execute(insert(VendaModelo).values(sku="Z", data=date(2025, 1, 2), unidades_vendidas=1, receita=1))
    sessao.rollback()


def test_parametros_ida_e_volta_e_substituicao_de_campanhas(sessao):
    assert parametros_servico.obter(sessao) is None
    parametros_servico.salvar(sessao, Parametros.model_validate(BASE))
    lido = parametros_servico.obter(sessao)
    assert lido.nivel_servico.B == 0.95 and lido.campanhas[0].inicio == date(2025, 1, 1)
    novo = {**BASE, "orcamento_90_dias": 2500, "campanhas": []}
    parametros_servico.salvar(sessao, Parametros.model_validate(novo))
    lido = parametros_servico.obter(sessao)
    assert lido.orcamento_90_dias == 2500 and lido.campanhas == []


def test_acao_e_atualizada_sem_duplicar(sessao):
    acoes_repo.salvar_acao(sessao, "A", "pendente")
    acoes_repo.salvar_acao(sessao, "A", "decidido", "liquidar")
    sessao.commit()
    assert contar(sessao, AcaoEstoqueParadoModelo) == 1
    assert acoes_repo.listar_acoes(sessao)["A"].observacao == "liquidar"


def test_dados_de_exemplo_carregam_no_banco(sessao):
    conteudos = {p.name: p.read_bytes() for p in PASTA_PADRAO.glob("*.csv")}
    r = carga_dados.carregar(conteudos, sessao)
    assert r.ok and r.linhas_gravadas["skus"] == 30
    assert r.linhas_gravadas["estoque"] > r.linhas_gravadas["vendas"] * 0.5


# --- script de carga por pasta ---
def test_script_pede_confirmacao_e_cancelar_nao_altera(sessao, capsys):
    carga_dados.carregar(conteudos_validos(), sessao)
    perguntas = []
    ok = executar(PASTA_PADRAO, sessao, confirmar=lambda t: perguntas.append(t) or False)
    saida = capsys.readouterr().out
    assert not ok and len(perguntas) == 1
    assert "SUBSTITUÍDOS" in saida and "Cancelado" in saida
    assert contar(sessao, SkuModelo) == 2


def test_script_confirmado_grava_dados_e_parametros_e_mostra_so_quantidades(sessao, capsys):
    assert executar(PASTA_PADRAO, sessao, confirmar=lambda t: True)
    saida = capsys.readouterr().out
    assert "skus: 30" in saida and "Parâmetros: gravados" in saida
    assert "SKU-001" not in saida  # nenhum valor de dado na tela
    assert parametros_servico.obter(sessao) is not None


def test_script_com_erro_nao_pergunta_nem_altera(sessao, tmp_path, capsys):
    for p in PASTA_PADRAO.glob("*.csv"):
        (tmp_path / p.name).write_bytes(p.read_bytes())
    (tmp_path / "vendas_diarias.csv").write_text("sku,data,unidades_vendidas,receita\nXX,2025-13-01,1,1\n")
    ok = executar(tmp_path, sessao, confirmar=lambda t: pytest.fail("não deveria perguntar"))
    saida = capsys.readouterr().out
    assert not ok and "bloqueiam a carga" in saida and "linha 2" in saida
    assert "XX" not in saida
    assert contar(sessao, SkuModelo) == 0
