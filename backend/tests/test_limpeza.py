"""Cada teste usa poucas linhas; os números dá para conferir à mão."""
import pandas as pd

import pytest

from app.dados.limpeza import (alertar_vendas_sem_saldo_anterior, converter_compras_para_unidades,
                               data_de_referencia, limpar, preencher_estoque,
                               remover_duplicados_identicos, remover_estoque_negativo)
from app.dados.leitor import ler_arquivos
from app.dados.validador import validar
from tests.auxiliares import conteudos_validos


def d(texto):
    return pd.Timestamp(texto)


def df_vendas(linhas):
    return pd.DataFrame(linhas, columns=["sku", "data", "unidades_vendidas", "receita"]).assign(
        data=lambda x: pd.to_datetime(x["data"]))


def df_estoque(linhas):
    return pd.DataFrame(linhas, columns=["sku", "data", "estoque_disponivel"]).assign(
        data=lambda x: pd.to_datetime(x["data"]))


def df_compras(linhas):
    c = pd.DataFrame(linhas, columns=["sku", "data_recebimento", "quantidade"])
    c["data_recebimento"] = pd.to_datetime(c["data_recebimento"])
    return c


def test_vendas_identicas_sao_removidas_e_alertadas():
    v = df_vendas([("A", "2025-01-01", 3, 15.0), ("A", "2025-01-01", 3, 15.0), ("A", "2025-01-02", 3, 15.0)])
    limpo, alertas = remover_duplicados_identicos(v, "t", "d")
    assert len(limpo) == 2
    assert alertas[0].quantidade == 1


def test_sem_duplicados_nao_gera_alerta():
    v = df_vendas([("A", "2025-01-01", 3, 15.0)])
    assert remover_duplicados_identicos(v, "t", "d")[1] == []


def test_caixa_vira_12_unidades_e_guarda_original():
    c = pd.DataFrame({"quantidade": [2, 5], "unidade": ["cx 12 un", "un"]})
    novo, alertas = converter_compras_para_unidades(c)
    assert list(novo["quantidade"]) == [24, 5]
    assert list(novo["quantidade_original"]) == [2, 5]
    assert list(novo["unidade_original"]) == ["cx 12 un", "un"]
    assert alertas[0].quantidade == 1


def test_estoque_negativo_e_removido_e_zero_nao():
    e = df_estoque([("A", "2025-01-01", -3), ("A", "2025-01-02", 0), ("A", "2025-01-03", 4)])
    limpo, alertas = remover_estoque_negativo(e)
    assert list(limpo["estoque_disponivel"]) == [0, 4]
    assert alertas[0].quantidade == 1


def test_data_de_referencia_e_a_mais_recente_entre_vendas_e_estoque():
    v = df_vendas([("A", "2025-01-05", 1, 1.0)])
    e = df_estoque([("A", "2025-01-09", 1)])
    assert data_de_referencia(v, e) == d("2025-01-09")
    assert data_de_referencia(v.iloc[0:0], e) == d("2025-01-09")  # vendas vazia


def test_preenche_saldo_anterior_mais_recebido_menos_vendido():
    # dia 1 lido = 10. Dia 2 sem leitura: recebe 5 e vende 3 -> 10 + 5 - 3 = 12
    e = df_estoque([("A", "2025-01-01", 10)])
    v = df_vendas([("A", "2025-01-02", 3, 9.0)])
    c = df_compras([("A", "2025-01-02", 5)])
    r, alertas = preencher_estoque(e, v, c, d("2025-01-02"))
    assert list(r["estoque_disponivel"]) == [10, 12]
    assert list(r["origem"]) == ["lido", "calculado"]
    assert alertas[0].quantidade == 1


def test_preenche_varios_dias_em_cadeia_ate_a_data_de_referencia():
    # 10 -> dia 2: vende 4 = 6 -> dia 3: sem movimento = 6 -> dia 4: vende 1 = 5
    e = df_estoque([("A", "2025-01-01", 10)])
    v = df_vendas([("A", "2025-01-02", 4, 1.0), ("A", "2025-01-04", 1, 1.0)])
    r, _ = preencher_estoque(e, v, df_compras([]), d("2025-01-04"))
    assert list(r["estoque_disponivel"]) == [10, 6, 6, 5]


def test_conta_negativa_vira_zero_ajustado_e_alerta():
    e = df_estoque([("A", "2025-01-01", 2)])
    v = df_vendas([("A", "2025-01-02", 5, 1.0)])  # 2 - 5 = -3 -> 0
    r, alertas = preencher_estoque(e, v, df_compras([]), d("2025-01-02"))
    assert list(r["estoque_disponivel"]) == [2, 0]
    assert list(r["origem"]) == ["lido", "ajustado"]
    assert [a.tipo for a in alertas] == ["dias_ajustados_para_zero"]


def test_conta_exatamente_zero_e_calculado_nao_ajustado():
    e = df_estoque([("A", "2025-01-01", 5)])
    v = df_vendas([("A", "2025-01-02", 5, 1.0)])
    r, _ = preencher_estoque(e, v, df_compras([]), d("2025-01-02"))
    assert list(r["estoque_disponivel"]) == [5, 0]
    assert list(r["origem"]) == ["lido", "calculado"]


def test_leitura_existente_nunca_e_sobrescrita():
    e = df_estoque([("A", "2025-01-01", 10), ("A", "2025-01-02", 1)])
    v = df_vendas([("A", "2025-01-02", 3, 1.0)])
    r, alertas = preencher_estoque(e, v, df_compras([]), d("2025-01-02"))
    assert list(r["estoque_disponivel"]) == [10, 1] and alertas == []


def test_nao_inventa_saldo_antes_da_primeira_leitura():
    e = df_estoque([("A", "2025-01-03", 8)])
    v = df_vendas([("A", "2025-01-01", 2, 1.0), ("A", "2025-01-03", 1, 1.0)])
    r, _ = preencher_estoque(e, v, df_compras([]), d("2025-01-03"))
    assert list(r["data"]) == [d("2025-01-03")]
    alertas = alertar_vendas_sem_saldo_anterior(v, r)
    assert alertas[0].quantidade == 1  # só a venda do dia 1


def test_sku_sem_vendas_e_sem_compras_mantem_o_saldo():
    e = df_estoque([("A", "2025-01-01", 7)])
    r, _ = preencher_estoque(e, df_vendas([]), df_compras([]), d("2025-01-04"))
    assert list(r["estoque_disponivel"]) == [7, 7, 7, 7]


def test_pedido_em_aberto_nao_entra_no_saldo():
    e = df_estoque([("A", "2025-01-01", 7)])
    c = df_compras([("A", None, 50)])
    r, _ = preencher_estoque(e, df_vendas([]), c, d("2025-01-03"))
    assert list(r["estoque_disponivel"]) == [7, 7, 7]


def test_sku_sem_nenhuma_leitura_valida_gera_alerta_e_mantem_vendas():
    c = conteudos_validos(estoque=[("A", "2025-01-01", -1)], vendas=[("B", "2025-01-02", 1, "2.00")])
    tabelas, _ = ler_arquivos(c)
    tipadas, erros = validar(tabelas)
    assert erros == []
    limpas, alertas = limpar(tipadas)
    tipos = {a.tipo: a.quantidade for a in alertas}
    assert tipos["skus_sem_leitura_de_estoque"] == 2  # A (só negativo) e B (nenhuma)
    assert tipos["vendas_antes_da_primeira_leitura"] == 1
    assert len(limpas["vendas"]) == 1 and limpas["estoque"].empty


def test_limpar_completo_com_descontinuado_e_caixa():
    c = conteudos_validos(compras=[("P1", "F1", "B", "2025-01-01", "2025-01-02", 2, "cx 12 un")],
                          estoque=[("B", "2025-01-01", 1)], vendas=[("B", "2025-01-02", 1, "2.00")])
    tabelas, _ = ler_arquivos(c)
    tipadas, _ = validar(tabelas)
    limpas, _ = limpar(tipadas)
    assert limpas["compras"]["quantidade"].iloc[0] == 24
    assert list(limpas["estoque"]["estoque_disponivel"]) == [1, 1 + 24 - 1]  # dia 2: 1 + 24 - 1
    assert "_linha" not in limpas["skus"].columns
    assert limpas["skus"].set_index("sku").loc["B", "status"] == "descontinuado"


@pytest.mark.parametrize("negativas, texto", [(1, "leitura de estoque negativa tratada como inválida"),
                                              (2, "leituras de estoque negativas tratadas como inválidas")])
def test_ajuste_no_singular_e_no_plural(negativas, texto):
    _, alertas = remover_estoque_negativo(df_estoque([("A", f"2026-01-0{i + 1}", -1) for i in range(negativas)]))
    assert [a.descricao for a in alertas] == [texto]
