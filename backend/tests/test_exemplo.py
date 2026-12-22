"""Garante que os dados fictícios de dados_exemplo/ passam e cobrem todos os casos."""
from pathlib import Path

import pytest

from app.dados.leitor import ARQUIVOS
from app.esquemas.parametros import Parametros
from app.servicos import carga_dados
from scripts.gerar_exemplo import PASTA_PADRAO, gerar


@pytest.fixture(scope="module")
def resultado():
    conteudos = {arq: (PASTA_PADRAO / arq).read_bytes() for arq, _ in ARQUIVOS.values()}
    return carga_dados.processar(conteudos)


def test_exemplo_nao_tem_erros(resultado):
    tabelas, erros, _ = resultado
    assert erros == [] and tabelas is not None


def test_exemplo_gera_os_alertas_esperados(resultado):
    tipos = {a.tipo for a in resultado[2]}
    assert {"vendas_duplicadas_removidas", "estoque_negativo_invalido", "dias_preenchidos",
            "compras_em_caixa_convertidas"} <= tipos


def test_exemplo_cobre_os_casos_do_negocio(resultado):
    t = resultado[0]
    skus, vendas, estoque, compras = t["skus"], t["vendas"], t["estoque"], t["compras"]
    assert len(skus) == 30
    assert (estoque["estoque_disponivel"] == 0).any()                        # ruptura
    assert compras["data_recebimento"].isna().any()                          # pedido em aberto
    assert (skus["unidade_compra"] == "cx 12 un").any()                      # compra em caixa
    assert (compras["unidade_original"] == "cx 12 un").any()
    assert (~skus["sku"].isin(vendas["sku"])).any()                          # SKU sem vendas
    assert (~skus["sku"].isin(compras["sku"])).any()                         # SKU sem compras
    ultimo = estoque.sort_values("data").groupby("sku").tail(1).set_index("sku")["estoque_disponivel"]
    desc = skus[skus["status"] == "descontinuado"]["sku"]
    assert len(desc) > 0 and (ultimo[desc] > 0).all()                        # descontinuado com estoque
    ultima_venda = vendas.groupby("sku")["data"].max()
    parados = ultima_venda[ultima_venda < estoque["data"].max() - __import__("pandas").Timedelta(days=90)]
    assert len(parados) > 0                                                  # sem venda há 90+ dias
    meses = (estoque["data"].max() - estoque["data"].min()).days / 30
    assert meses >= 17


def test_parametros_de_exemplo_sao_validos():
    p = Parametros.model_validate_json((PASTA_PADRAO / "parametros.json").read_bytes())
    assert len(p.campanhas) == 2


def test_gerador_e_deterministico(tmp_path: Path):
    gerar(tmp_path)
    for arquivo in tmp_path.iterdir():
        assert arquivo.read_bytes() == (PASTA_PADRAO / arquivo.name).read_bytes()
