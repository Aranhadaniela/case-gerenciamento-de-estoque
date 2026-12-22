"""Orçamento com sugestões feitas à mão: ordem, saldo, dependência entre compras do mesmo SKU."""
import pandas as pd

from app.calculo.orcamento import (DENTRO, FORA, MOTIVO_DEPENDE, MOTIVO_MARGEM, MOTIVO_SALDO,
                                   aplicar_orcamento, resumir)

COLUNAS = ["sku", "fornecedor", "classe", "data_pedido", "valor", "margem_unitaria", "margem_protegida",
           "prioridade", "ordem_no_sku"]


def sug(*linhas):
    """(sku, valor, prioridade[, ordem_no_sku, margem_unitaria])"""
    registros = []
    for l in linhas:
        sku, valor, prio = l[:3]
        ordem = l[3] if len(l) > 3 else 1
        margem = l[4] if len(l) > 4 else 5.0
        registros.append({"sku": sku, "fornecedor": "F1", "classe": "A", "data_pedido": pd.Timestamp("2025-07-01"),
                          "valor": float(valor), "margem_unitaria": margem, "margem_protegida": prio * valor,
                          "prioridade": float(prio), "ordem_no_sku": ordem})
    return pd.DataFrame(registros, columns=COLUNAS)


def situacoes(df):
    return {(r["sku"], r["ordem_no_sku"]): r["situacao"] for _, r in df.iterrows()}


def test_escolhe_a_de_maior_prioridade_e_passa_para_a_proxima_se_nao_couber():
    # orçamento 150: A (100, prio 5) entra, saldo 50; B (60, prio 4) não cabe; C (50, prio 3) cabe
    r = aplicar_orcamento(sug(("A", 100, 5), ("B", 60, 4), ("C", 50, 3)), 150)
    assert situacoes(r) == {("A", 1): DENTRO, ("B", 1): FORA, ("C", 1): DENTRO}
    assert r.set_index("sku").loc["B", "motivo_orcamento"] == MOTIVO_SALDO
    assert list(r.sort_values("ordem_aprovacao").dropna(subset=["ordem_aprovacao"])["sku"]) == ["A", "C"]


def test_valor_exatamente_igual_ao_saldo_cabe():
    r = aplicar_orcamento(sug(("A", 100, 5), ("B", 50, 4)), 150)
    assert set(r["situacao"]) == {DENTRO}
    assert resumir(r, 150, {})["saldo"] == 0


def test_um_centavo_acima_do_saldo_nao_cabe():
    r = aplicar_orcamento(sug(("A", 100, 5), ("B", 50.01, 4)), 150)
    assert situacoes(r) == {("A", 1): DENTRO, ("B", 1): FORA}


def test_orcamento_que_nao_cobre_tudo_separa_dentro_e_fora_nos_totais():
    r = aplicar_orcamento(sug(("A", 100, 5), ("B", 60, 4), ("C", 50, 3)), 150)
    t = resumir(r, 150, {"pedidos": 0})
    assert (t["necessidade_total"], t["dentro_do_orcamento"], t["fora_do_orcamento"], t["saldo"]) == (210, 150, 60, 0)
    assert t["margem_protegida"] == 5 * 100 + 3 * 50 and t["margem_em_risco"] == 4 * 60
    assert (t["sugestoes_dentro"], t["sugestoes_fora"]) == (2, 1)


def test_segunda_compra_so_concorre_depois_da_primeira():
    # A tem 2 compras: A1 (prio 1, valor 80) e A2 (prio 10, valor 10). B1 (prio 5, valor 50).
    # A2 tem prioridade maior que B1, mas só entra depois de A1. Ordem de aprovação: B1, A1, A2.
    r = aplicar_orcamento(sug(("A", 80, 1, 1), ("A", 10, 10, 2), ("B", 50, 5)), 150)
    ordem = {(x["sku"], x["ordem_no_sku"]): x["ordem_aprovacao"] for _, x in r.iterrows()}
    assert ordem == {("B", 1): 1, ("A", 1): 2, ("A", 2): 3}


def test_segunda_compra_fica_fora_se_a_primeira_nao_coube_mesmo_que_caiba_no_saldo():
    # orçamento 100: B1 (50) entra, saldo 50; A1 (80) não cabe -> A2 (10 cabe!) fica fora porque depende de A1
    r = aplicar_orcamento(sug(("A", 80, 1, 1), ("A", 10, 10, 2), ("B", 50, 5)), 100)
    s = situacoes(r)
    assert s == {("A", 1): FORA, ("A", 2): FORA, ("B", 1): DENTRO}
    segunda = r[(r["sku"] == "A") & (r["ordem_no_sku"] == 2)].iloc[0]
    assert segunda["motivo_orcamento"] == MOTIVO_DEPENDE


def test_empate_de_prioridade_usa_a_ordem_do_codigo_do_sku():
    # só cabe uma das duas (orçamento 100); prioridades iguais -> entra a de código menor
    r = aplicar_orcamento(sug(("B", 100, 5), ("A", 100, 5)), 100)
    assert situacoes(r) == {("A", 1): DENTRO, ("B", 1): FORA}


def test_prioridade_zero_entra_por_ultimo_se_sobrar_saldo():
    r = aplicar_orcamento(sug(("R", 10, 0), ("A", 100, 5)), 110)
    assert set(r["situacao"]) == {DENTRO}
    assert r.set_index("sku").loc["A", "ordem_aprovacao"] == 1 and r.set_index("sku").loc["R", "ordem_aprovacao"] == 2
    r = aplicar_orcamento(sug(("R", 10, 0), ("A", 100, 5)), 100)
    assert situacoes(r) == {("R", 1): FORA, ("A", 1): DENTRO}


def test_margem_negativa_ou_zero_fica_fora_e_bloqueia_as_seguintes():
    r = aplicar_orcamento(sug(("A", 10, -3, 1, -1.0), ("A", 10, 5, 2), ("B", 10, 1, 1, 0.0)), 1000)
    assert set(r["situacao"]) == {FORA}
    por_chave = {(x["sku"], x["ordem_no_sku"]): x["motivo_orcamento"] for _, x in r.iterrows()}
    assert por_chave == {("A", 1): MOTIVO_MARGEM, ("A", 2): MOTIVO_DEPENDE, ("B", 1): MOTIVO_MARGEM}


def test_skus_todas_parte_ou_nenhuma_compra_aprovada():
    # A: 2 compras, as 2 aprovadas. B: 2 compras, só a 1ª. C: 1 compra, nenhuma.
    r = aplicar_orcamento(sug(("A", 10, 9, 1), ("A", 10, 8, 2), ("B", 10, 7, 1), ("B", 100, 6, 2), ("C", 200, 5)), 40)
    t = resumir(r, 40, {})
    assert (t["skus_todas_aprovadas"], t["skus_parte_aprovada"], t["skus_nenhuma_aprovada"]) == (1, 1, 1)
    assert t["skus_com_sugestao"] == 3


def test_totais_por_mes_fornecedor_e_classe():
    s = sug(("A", 100, 5), ("B", 60, 4))
    s.loc[1, ["fornecedor", "classe", "data_pedido"]] = ["F2", "C", pd.Timestamp("2025-08-02")]
    t = resumir(aplicar_orcamento(s, 100), 100, {})
    assert t["por_mes"]["2025-07"]["dentro"] == 100 and t["por_mes"]["2025-08"]["fora"] == 60
    assert t["por_fornecedor"]["F2"]["necessidade"] == 60 and t["por_classe"]["C"]["sugestoes"] == 1


def test_sem_sugestoes_nao_quebra():
    vazio = sug()
    vazio["data_pedido"] = vazio["data_pedido"].astype("datetime64[ns]")
    t = resumir(aplicar_orcamento(vazio, 500), 500, {})
    assert t["necessidade_total"] == 0 and t["saldo"] == 500 and t["skus_com_sugestao"] == 0
