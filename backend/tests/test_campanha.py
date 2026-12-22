"""Fator da campanha com grades pequenas. Campanha cadastrada em 2025; o ano anterior é 2024."""
import numpy as np
import pandas as pd

from app.calculo.campanha import calcular_fatores

CAMP = ("Promo", pd.Timestamp("2025-06-10"), pd.Timestamp("2025-06-16"))  # 7 dias; ano anterior: 2024-06-10 a 16
INICIO = pd.Timestamp("2024-06-10")


def sku_grade(sku, vendas_normal, vendas_campanha, dias_normais=28, dias_campanha=7, rupturas=0):
    """Linhas dos dias normais (terminando no dia anterior à campanha) e dos dias da campanha."""
    linhas = []
    for i in range(dias_normais):
        linhas.append((sku, INICIO - pd.Timedelta(days=dias_normais - i), vendas_normal, True, False))
    for i in range(dias_campanha):
        linhas.append((sku, INICIO + pd.Timedelta(days=i), vendas_campanha, False, i < rupturas))
    df = pd.DataFrame(linhas, columns=["sku", "data", "unidades_vendidas", "valido", "ruptura"])
    df["ajustado"] = False
    df["sem_leitura"] = False
    return df


def fator(*grades, camp=CAMP):
    return calcular_fatores(pd.concat(grades, ignore_index=True), [camp])[0]


def test_fator_e_soma_das_medias_da_campanha_sobre_soma_das_normais():
    # A: normal 2, campanha 4. B: normal 3, campanha 6. fator = (4 + 6) / (2 + 3) = 2
    f = fator(sku_grade("A", 2, 4), sku_grade("B", 3, 6))
    assert f["fator"] == 2.0 and f["skus_na_conta"] == 2 and not f["sem_historico"]


def test_o_fator_pesa_pelo_volume_nao_e_media_dos_fatores():
    # A: 10 -> 20 (x2). B: 1 -> 1 (x1). Soma: 21 / 11 (não 1,5)
    f = fator(sku_grade("A", 10, 20), sku_grade("B", 1, 1))
    assert abs(f["fator"] - 21 / 11) < 1e-12


def test_fator_minimo_e_1():
    f = fator(sku_grade("A", 4, 2))
    assert f["fator"] == 1.0 and f["fator_bruto"] == 0.5 and not f["sem_historico"]


def test_sku_com_27_dias_normais_fica_de_fora():
    f = fator(sku_grade("A", 2, 4), sku_grade("B", 1, 100, dias_normais=27))
    assert f["skus_na_conta"] == 1 and f["fator"] == 2.0


def test_sku_com_menos_de_7_dias_sem_ruptura_na_campanha_fica_de_fora():
    # B tem 2 rupturas na campanha: sobram 5 dias (< 7). A tem 7.
    f = fator(sku_grade("A", 2, 4), sku_grade("B", 1, 100, rupturas=2))
    assert f["skus_na_conta"] == 1 and f["fator"] == 2.0


def test_ruptura_na_campanha_sai_da_media_da_campanha():
    # campanha de 9 dias, 2 em ruptura (vendas 0 nesses dias): média só dos 7 restantes (4)
    camp = ("Promo", pd.Timestamp("2025-06-10"), pd.Timestamp("2025-06-18"))
    g = sku_grade("A", 2, 4, dias_campanha=9, rupturas=2)
    g.loc[g["ruptura"], "unidades_vendidas"] = 0
    assert fator(g, camp=camp)["fator"] == 2.0


def test_sem_historico_usa_fator_1():
    f = fator(sku_grade("A", 2, 4, dias_normais=10))
    assert f["fator"] == 1.0 and f["sem_historico"] and f["skus_na_conta"] == 0 and f["fator_bruto"] is None


def test_sem_nenhum_dado_do_ano_anterior():
    vazio = sku_grade("A", 2, 4)
    vazio["data"] = vazio["data"] + pd.DateOffset(years=5)  # histórico longe da campanha
    assert calcular_fatores(vazio, [CAMP])[0]["sem_historico"]


def test_dias_normais_pulam_outra_campanha_e_pegam_os_28_validos_anteriores():
    # os 28 dias normais têm uma "outra campanha" (valido=False) logo antes; o cálculo usa os
    # 28 válidos mais antigos que ela. Aqui: 10 dias de outra campanha (vendas 50), 28 normais (vendas 2) antes.
    g = sku_grade("A", 2, 4, dias_normais=38)
    g.loc[g.index[28:38], ["valido", "unidades_vendidas"]] = [False, 50]  # 10 dias mais recentes antes da campanha
    f = fator(g)
    assert f["fator"] == 2.0 and f["skus_na_conta"] == 1


def test_normal_zero_nao_divide_por_zero():
    f = fator(sku_grade("A", 0, 5))
    assert f["fator"] == 1.0 and f["sem_historico"]
