import pandas as pd
import pytest

from app.dados.leitor import ARQUIVOS, ler_arquivos
from app.dados.validador import validar
from tests.auxiliares import conteudos_validos


def erros_de(**trocas):
    tabelas, erros = ler_arquivos(conteudos_validos(**trocas))
    _, erros_val = validar(tabelas)
    return erros + erros_val


def test_conjunto_minimo_e_valido():
    assert erros_de() == []


def test_arquivo_ausente():
    c = conteudos_validos()
    del c["compras.csv"]
    _, erros = ler_arquivos(c)
    assert [(e.arquivo, e.motivo) for e in erros] == [("compras.csv", "arquivo ausente")]


def test_coluna_ausente_aponta_arquivo_e_coluna():
    c = conteudos_validos()
    c["fornecedores.csv"] = b"fornecedor\nF1\n"
    _, erros = ler_arquivos(c)
    assert len(erros) == 1 and erros[0].arquivo == "fornecedores.csv"
    assert erros[0].motivo == "coluna ausente: nome_fornecedor"


def test_numero_da_linha_conta_o_cabecalho():
    # cabeçalho = linha 1; a segunda venda está na linha 3
    erros = erros_de(vendas=[("A", "2025-01-02", 3, "15.00"), ("A", "2025-01-03", "x", "1")])
    assert [(e.linha, e.motivo) for e in erros] == [(3, "número inválido em unidades_vendidas")]


@pytest.mark.parametrize("data", ["2025-13-45", "02/01/2025", "2025-1-2", ""])
def test_data_invalida(data):
    erros = erros_de(vendas=[("A", data, 3, "15.00")])
    assert len(erros) == 1 and "data inválida" in erros[0].motivo


def test_decimal_com_virgula_e_numero_invalido():
    erros = erros_de(vendas=[("A", "2025-01-02", 3, '"1,5"')])
    assert [e.motivo for e in erros] == ["número inválido em receita"]


def test_unidades_fracionadas_e_negativas():
    erros = erros_de(vendas=[("A", "2025-01-02", "2.5", "1"), ("A", "2025-01-03", "-1", "1")])
    assert sorted(e.motivo for e in erros) == ["unidades_vendidas deve ser inteiro",
                                               "unidades_vendidas deve ser pelo menos 0"]


def test_sku_fora_do_cadastro_em_todos_os_arquivos():
    erros = erros_de(vendas=[("Z", "2025-01-02", 1, "1")], estoque=[("Z", "2025-01-01", 1)],
                     compras=[("P1", "F1", "Z", "2025-01-01", "", 1, "un")])
    assert sorted(e.arquivo for e in erros) == ["compras.csv", "estoque_diario.csv", "vendas_diarias.csv"]
    assert all(e.motivo == "SKU fora do cadastro" for e in erros)


def test_fornecedor_fora_do_cadastro():
    erros = erros_de(compras=[("P1", "F9", "A", "2025-01-01", "", 1, "un")])
    assert [e.motivo for e in erros] == ["fornecedor fora do cadastro de fornecedores"]


def test_unidade_desconhecida():
    erros = erros_de(compras=[("P1", "F1", "A", "2025-01-01", "", 1, "cx 6 un")])
    assert len(erros) == 1 and "valor não aceito em unidade" in erros[0].motivo


def test_status_desconhecido_e_moq_zero():
    skus = [("A", "m", "d", "c", "pausado", "1", "2", "F1", "un", 0)]
    erros = erros_de(skus=skus)
    assert sorted(e.motivo.split(" (")[0] for e in erros) == ["moq deve ser pelo menos 1",
                                                              "valor não aceito em status"]


def test_vendas_mesmo_sku_e_data_com_valores_diferentes_e_erro():
    erros = erros_de(vendas=[("A", "2025-01-02", 3, "15"), ("A", "2025-01-02", 4, "20")])
    assert len(erros) == 2 and all("valores diferentes" in e.motivo for e in erros)


def test_vendas_identicas_nao_sao_erro_na_validacao():
    assert erros_de(vendas=[("A", "2025-01-02", 3, "15"), ("A", "2025-01-02", 3, "15")]) == []


def test_estoque_negativo_nao_e_erro_na_validacao():
    assert erros_de(estoque=[("A", "2025-01-01", -5)]) == []


def test_recebimento_antes_do_pedido_e_quantidade_zero():
    erros = erros_de(compras=[("P1", "F1", "A", "2025-01-10", "2025-01-05", 0, "un")])
    assert sorted(e.motivo for e in erros) == ["data_recebimento anterior a data_pedido",
                                               "quantidade deve ser maior que 0"]


def test_po_e_sku_repetidos():
    c = [("P1", "F1", "A", "2025-01-01", "", 1, "un"), ("P1", "F1", "A", "2025-01-02", "", 1, "un")]
    assert [e.motivo for e in erros_de(compras=c)] == ["po_id e sku repetidos"]


def test_mesmo_po_com_skus_diferentes_e_aceito():
    c = [("P1", "F1", "A", "2025-01-01", "", 1, "un"), ("P1", "F1", "B", "2025-01-01", "", 1, "cx 12 un")]
    assert erros_de(compras=c) == []


def test_todos_os_erros_vem_de_uma_vez():
    erros = erros_de(vendas=[("Z", "xx", "y", "1")], estoque=[("A", "2025-01-01", "q")])
    assert len(erros) >= 4


def test_motivos_nao_repetem_valores_dos_dados():
    erros = erros_de(vendas=[("SEGREDO", "2025-99-99", "abc", "1")])
    assert all("SEGREDO" not in e.motivo and "abc" not in e.motivo for e in erros)


def test_bom_colunas_extras_e_linhas_em_branco_mantem_numeracao():
    c = conteudos_validos()
    c["fornecedores.csv"] = "﻿fornecedor,nome_fornecedor,extra\nF1,Forn,x\n\nF2,Forn2,y\n".encode("utf-8")
    tabelas, erros = ler_arquivos(c)
    assert erros == []
    assert list(tabelas["fornecedores"]["_linha"]) == [2, 4]  # a linha 3 (em branco) foi pulada


def test_arquivo_fora_de_utf8():
    c = conteudos_validos()
    c["skus.csv"] = "sku\nação\n".encode("latin-1")
    _, erros = ler_arquivos(c)
    assert erros[0].motivo == "arquivo não está em UTF-8"


def test_tabelas_saem_tipadas():
    tabelas, erros = ler_arquivos(conteudos_validos())
    tipadas, erros = validar(tabelas)
    assert pd.api.types.is_datetime64_any_dtype(tipadas["vendas"]["data"])
    assert tipadas["skus"]["moq"].dtype == "int64"
    assert tipadas["skus"]["custo_unitario"].iloc[0] == 2.5


def test_sem_nenhuma_data_nao_ha_data_de_referencia():
    erros = erros_de(vendas=[], estoque=[])
    assert [e.motivo for e in erros] == ["vendas e estoque sem nenhuma linha: não há data de referência"]


def test_todos_os_arquivos_esperados_estao_listados():
    assert {a for a, _ in ARQUIVOS.values()} == {"skus.csv", "vendas_diarias.csv", "estoque_diario.csv",
                                                 "compras.csv", "fornecedores.csv"}


def test_custo_ou_preco_menor_ou_igual_a_zero_bloqueia():
    skus = [("A", "m", "d", "c", "ativo", "0", "5", "F1", "un", 1),
            ("B", "m", "d", "c", "ativo", "2", "-1", "F1", "un", 1),
            ("C", "m", "d", "c", "ativo", "2", "5", "F1", "un", 1)]
    erros = erros_de(skus=skus)
    assert sorted((e.linha, e.motivo) for e in erros) == [(2, "custo_unitario deve ser maior que 0"),
                                                          (3, "preco_venda deve ser maior que 0")]
