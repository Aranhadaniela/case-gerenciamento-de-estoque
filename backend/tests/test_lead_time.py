import numpy as np
import pandas as pd

from app.calculo.lead_time import calcular_lead_time

SKUS = pd.DataFrame({"sku": ["A", "B", "C"], "fornecedor": ["F1", "F1", "F2"]})


def compras(linhas):
    """(po, sku, fornecedor, dias de lead time ou None)."""
    registros = []
    for po, sku, forn, dias in linhas:
        pedido = pd.Timestamp("2025-01-01")
        registros.append({"po_id": po, "sku": sku, "fornecedor": forn, "data_pedido": pedido,
                          "data_recebimento": pedido + pd.Timedelta(days=dias) if dias is not None else pd.NaT})
    df = pd.DataFrame(registros, columns=["po_id", "sku", "fornecedor", "data_pedido", "data_recebimento"])
    for coluna in ("data_pedido", "data_recebimento"):
        df[coluna] = df[coluna].astype("datetime64[ns]")
    return df


def linha(resultado, sku):
    return resultado.set_index("sku").loc[sku]


def test_usa_o_sku_com_5_pedidos_recebidos():
    # 4, 6, 5, 5, 5 -> média 5; desvios -1, 1, 0, 0, 0 -> 2 / (5-1) = 0,5 -> desvio raiz(0,5)
    c = compras([(f"P{i}", "A", "F1", d) for i, d in enumerate([4, 6, 5, 5, 5])])
    r = linha(calcular_lead_time(SKUS, c), "A")
    assert r["fonte_lead_time"] == "sku" and r["lead_time"] == 5
    assert abs(r["desvio_lead_time"] - 0.5 ** 0.5) < 1e-12 and r["pedidos_sku"] == 5


def test_com_4_pedidos_no_sku_usa_o_fornecedor():
    # SKU A tem 4 pedidos (10 dias cada); B (mesmo fornecedor F1) tem 2 pedidos de 20 dias
    c = compras([(f"P{i}", "A", "F1", 10) for i in range(4)] + [("Q1", "B", "F1", 20), ("Q2", "B", "F1", 20)])
    r = linha(calcular_lead_time(SKUS, c), "A")
    assert r["fonte_lead_time"] == "fornecedor" and r["pedidos_fornecedor"] == 6
    assert abs(r["lead_time"] - (4 * 10 + 2 * 20) / 6) < 1e-12  # 80 / 6


def test_pedido_em_aberto_nao_conta():
    c = compras([("P1", "A", "F1", 7), ("P2", "A", "F1", None)])
    r = linha(calcular_lead_time(SKUS, c), "A")
    assert r["pedidos_fornecedor"] == 1 and r["lead_time"] == 7


def test_um_pedido_so_tem_desvio_zero():
    r = linha(calcular_lead_time(SKUS, compras([("P1", "A", "F1", 7)])), "A")
    assert r["lead_time"] == 7 and r["desvio_lead_time"] == 0


def test_sem_pedidos_no_sku_nem_no_fornecedor_fica_vazio_e_sem_dados():
    r = linha(calcular_lead_time(SKUS, compras([("P1", "A", "F1", 7)])), "C")  # C é do fornecedor F2
    assert r["fonte_lead_time"] == "sem_dados"
    assert np.isnan(r["lead_time"]) and np.isnan(r["desvio_lead_time"])


def test_sem_nenhuma_compra():
    r = calcular_lead_time(SKUS, compras([]))
    assert set(r["fonte_lead_time"]) == {"sem_dados"} and r["lead_time"].isna().all()


def test_sku_sem_nenhum_pedido_usa_o_lead_time_do_fornecedor_do_cadastro():
    # B não tem pedido algum. Seu fornecedor no cadastro é F1; os pedidos de A (também F1)
    # são 10, 12 e 14 dias -> média 12. C é de F2 e não ganha nada.
    c = compras([("P1", "A", "F1", 10), ("P2", "A", "F1", 12), ("P3", "A", "F1", 14)])
    r = calcular_lead_time(SKUS, c)
    b = linha(r, "B")
    assert b["pedidos_sku"] == 0 and b["fonte_lead_time"] == "fornecedor"
    assert b["lead_time"] == 12 and b["desvio_lead_time"] == 2  # desvio amostral de 10, 12, 14
    assert linha(r, "C")["fonte_lead_time"] == "sem_dados"
