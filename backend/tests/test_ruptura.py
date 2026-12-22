"""Venda perdida: grades pequenas montadas à mão. Dia 0 = data de ruptura, os outros são offsets."""
import numpy as np
import pandas as pd

from app.calculo.ruptura import estimar_venda_perdida, resumir_venda_perdida

BASE = pd.Timestamp("2025-01-01")


def grade(offsets, validos=(), ruptura=(), campanha=(), vendas=None, sku="A"):
    """Uma linha por dia em `offsets` (dia = BASE + offset). Dias em `validos` vendem 3 por padrão."""
    vendas = vendas or {}
    linhas = []
    for o in offsets:
        linhas.append({"sku": sku, "data": BASE + pd.Timedelta(days=o),
                       "unidades_vendidas": vendas.get(o, 3 if o in validos else 0),
                       "valido": o in validos, "ruptura": o in ruptura, "campanha": o in campanha})
    return pd.DataFrame(linhas)


def test_estimativa_e_a_media_dos_dias_validos_e_perda_e_estimada_menos_vendido():
    # ruptura no dia 0, vendeu 1. Dias válidos 1..7 vendendo 3 -> estimada 3 -> perdeu 3 - 1 = 2
    g = grade(range(-3, 10), validos=range(1, 8), ruptura=[0], vendas={0: 1})
    r = estimar_venda_perdida(g).iloc[0]
    assert r["dias_validos_intervalo"] == 7 and r["demanda_estimada"] == 3
    assert r["unidades_perdidas"] == 2 and not r["sem_estimativa"]


def test_vendido_acima_da_estimativa_nao_gera_perda_negativa():
    g = grade(range(-3, 10), validos=range(1, 8), ruptura=[0], vendas={0: 5})
    assert estimar_venda_perdida(g).iloc[0]["unidades_perdidas"] == 0


def test_com_7_dias_validos_estima_e_com_6_deixa_vazio():
    com7 = estimar_venda_perdida(grade(range(0, 10), validos=range(1, 8), ruptura=[0])).iloc[0]
    com6 = estimar_venda_perdida(grade(range(0, 10), validos=range(1, 7), ruptura=[0])).iloc[0]
    assert com7["dias_validos_intervalo"] == 7 and not com7["sem_estimativa"]
    assert com6["dias_validos_intervalo"] == 6 and com6["sem_estimativa"]
    assert np.isnan(com6["demanda_estimada"]) and np.isnan(com6["unidades_perdidas"])  # vazio, não zero


def test_intervalo_e_de_28_dias_antes_e_28_depois():
    # válidos em -28 e +28 entram; em -29 e +29 não
    dentro = estimar_venda_perdida(grade(range(-30, 31), validos=[-28, 28, 1, 2, 3, 4, 5], ruptura=[0])).iloc[0]
    fora = estimar_venda_perdida(grade(range(-30, 31), validos=[-29, 29, 1, 2, 3, 4, 5], ruptura=[0])).iloc[0]
    assert dentro["dias_validos_intervalo"] == 7 and fora["dias_validos_intervalo"] == 5


def test_nao_usa_a_demanda_atual_para_ruptura_antiga():
    # começo do histórico vende 2 por dia; 100 dias depois passa a vender 10 por dia.
    vendas = {o: 2 for o in range(-40, 41)} | {o: 10 for o in range(100, 200)}
    g = grade(range(-40, 200), validos=list(range(-40, 0)) + list(range(1, 41)) + list(range(100, 200)),
              ruptura=[0], vendas=vendas)
    assert estimar_venda_perdida(g).iloc[0]["demanda_estimada"] == 2


def test_ruptura_em_dia_de_campanha_usa_demanda_normal_e_e_contada():
    g = grade(range(0, 10), validos=range(1, 8), ruptura=[0], campanha=[0])
    r = estimar_venda_perdida(g).iloc[0]
    assert r["campanha"] and r["demanda_estimada"] == 3


def test_so_dias_de_ruptura_viram_linhas():
    g = grade(range(0, 10), validos=range(2, 9), ruptura=[0, 1])
    assert list(estimar_venda_perdida(g)["data"]) == [BASE, BASE + pd.Timedelta(days=1)]


def test_skus_diferentes_nao_se_misturam():
    a = grade(range(0, 10), validos=range(1, 8), ruptura=[0], sku="A")
    b = grade(range(0, 10), validos=range(1, 8), ruptura=[0], sku="B", vendas={o: 6 for o in range(1, 8)})
    r = estimar_venda_perdida(pd.concat([a, b])).set_index("sku")
    assert r.loc["A", "demanda_estimada"] == 3 and r.loc["B", "demanda_estimada"] == 6


# --- resumo: receita, margem, últimos 90 dias, total ---
def test_receita_e_margem_e_periodo_dos_90_dias():
    ref = pd.Timestamp("2025-12-31")
    dias = pd.DataFrame({
        "sku": ["A", "A", "A"],
        "data": [pd.Timestamp("2025-12-31"), pd.Timestamp("2025-10-03"), pd.Timestamp("2025-10-02")],
        "vendido": [0, 0, 0], "dias_validos_intervalo": [20, 20, 7],
        "demanda_estimada": [4.0, 2.0, np.nan], "unidades_perdidas": [4.0, 2.0, np.nan],
        "sem_estimativa": [False, False, True], "campanha": [False, False, False]})
    skus = pd.DataFrame({"sku": ["A", "B"], "preco_venda": [10.0, 5.0], "custo_unitario": [6.0, 2.0]})
    por_sku, totais = resumir_venda_perdida(dias, skus, ref)
    a = por_sku.iloc[0]
    # 2025-12-31 menos 89 dias = 2025-10-03: o dia 03/10 entra nos 90 dias, o 02/10 não.
    assert a["dias_ruptura"] == 3 and a["dias_ruptura_90d"] == 2
    assert a["dias_sem_estimativa"] == 1 and a["dias_sem_estimativa_90d"] == 0
    assert a["unidades_perdidas"] == 6 and a["unidades_perdidas_90d"] == 6
    assert a["receita_perdida"] == 60 and a["margem_perdida"] == 24  # 6 un * 10 ; 6 un * (10 - 6)
    assert len(por_sku) == 1  # B não teve ruptura
    h = totais["historico"]
    assert (h["dias_ruptura"], h["dias_sem_estimativa"], h["unidades_perdidas"]) == (3, 1, 6)
    assert totais["ultimos_90_dias"]["dias_ruptura"] == 2
    assert totais["estimativa"] is True and "SUBESTIMADO" in totais["observacao"]


def test_total_soma_os_skus_e_sem_ruptura_da_tudo_zero():
    ref = pd.Timestamp("2025-12-31")
    skus = pd.DataFrame({"sku": ["A", "B"], "preco_venda": [10.0, 5.0], "custo_unitario": [6.0, 2.0]})
    vazio = pd.DataFrame(columns=["sku", "data", "vendido", "dias_validos_intervalo", "demanda_estimada",
                                  "unidades_perdidas", "sem_estimativa", "campanha"])
    vazio["data"] = vazio["data"].astype("datetime64[ns]")
    por_sku, totais = resumir_venda_perdida(vazio, skus, ref)
    assert por_sku.empty and totais["historico"]["margem_perdida"] == 0 and totais["skus_com_ruptura"] == 0
    dias = pd.DataFrame({"sku": ["A", "B"], "data": [ref, ref], "vendido": [0, 0],
                         "dias_validos_intervalo": [9, 9], "demanda_estimada": [1.0, 3.0],
                         "unidades_perdidas": [1.0, 3.0], "sem_estimativa": [False, False],
                         "campanha": [False, False]})
    _, totais = resumir_venda_perdida(dias, skus, ref)
    assert totais["historico"]["receita_perdida"] == 1 * 10 + 3 * 5
    assert totais["historico"]["margem_perdida"] == 1 * 4 + 3 * 3


def test_margem_negativa_e_mantida_e_sinalizada():
    ref = pd.Timestamp("2025-12-31")
    skus = pd.DataFrame({"sku": ["A"], "preco_venda": [4.0], "custo_unitario": [6.0]})
    dias = pd.DataFrame({"sku": ["A"], "data": [ref], "vendido": [0], "dias_validos_intervalo": [9],
                         "demanda_estimada": [2.0], "unidades_perdidas": [2.0], "sem_estimativa": [False],
                         "campanha": [False]})
    por_sku, _ = resumir_venda_perdida(dias, skus, ref)
    assert por_sku.iloc[0]["margem_perdida"] == -4 and por_sku.iloc[0]["margem_unitaria_negativa"]
