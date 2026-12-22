import math

import numpy as np
import pandas as pd
import pytest

from app.calculo.estoque_seguranca import (calcular_estoque_e_ponto, calcular_z, estoque_seguranca,
                                           ponto_de_pedido)
from app.calculo.parametros_estoque import calcular_parametros_por_sku

NIVEIS = {"A": 0.975, "B": 0.95, "C": 0.90}


def test_z_conhecidos():
    assert calcular_z(0.5) == 0
    assert abs(calcular_z(0.975) - 1.95996) < 1e-4
    assert abs(calcular_z(0.95) - 1.64485) < 1e-4


def test_formula_so_com_variacao_da_demanda():
    # z=2 (qualquer valor), L=4, desvio_d=3, d=10, desvio_L=0 -> 2 * raiz(4 * 9) = 2 * 6 = 12
    assert estoque_seguranca(2, 4, 3, 10, 0) == 12


def test_formula_com_as_duas_variacoes():
    # z=1, L=4, desvio_d=2, d=10, desvio_L=1 -> raiz(4*4 + 100*1) = raiz(116)
    assert estoque_seguranca(1, 4, 2, 10, 1) == math.sqrt(116)


def test_ponto_de_pedido():
    assert ponto_de_pedido(10, 4, 12) == 52  # 10 * 4 + 12


def base(**campos):
    padrao = dict(sku="A", status="ativo", nivel_servico=0.975, demanda_diaria=10.0, desvio_demanda=3.0,
                  sem_dados_demanda=False, lead_time=4.0, desvio_lead_time=0.0, fonte_lead_time="sku")
    padrao.update(campos)
    return pd.DataFrame([padrao])


def calc(**campos):
    return calcular_estoque_e_ponto(base(**campos)).iloc[0]


def test_calculo_completo_de_um_sku():
    r = calc()
    assert abs(r["estoque_seguranca"] - calcular_z(0.975) * 6) < 1e-9
    assert abs(r["ponto_pedido"] - (40 + calcular_z(0.975) * 6)) < 1e-9


def test_sem_vendas_nos_dias_validos_da_zero_sem_erro_de_divisao():
    r = calc(demanda_diaria=0.0, desvio_demanda=0.0)
    assert r["estoque_seguranca"] == 0 and r["ponto_pedido"] == 0


def test_demanda_desconhecida_deixa_tudo_vazio_e_nao_zero():
    r = calc(demanda_diaria=np.nan, desvio_demanda=np.nan, sem_dados_demanda=True)
    assert np.isnan(r["estoque_seguranca"]) and np.isnan(r["ponto_pedido"])


def test_sem_lead_time_deixa_tudo_vazio():
    r = calc(lead_time=np.nan, desvio_lead_time=np.nan, fonte_lead_time="sem_dados")
    assert np.isnan(r["estoque_seguranca"]) and np.isnan(r["ponto_pedido"])


def test_sem_lead_time_e_sem_vendas_continua_vazio():
    r = calc(demanda_diaria=0.0, desvio_demanda=0.0, lead_time=np.nan, desvio_lead_time=np.nan,
             fonte_lead_time="sem_dados")
    assert np.isnan(r["estoque_seguranca"]) and np.isnan(r["ponto_pedido"])


def test_descontinuado_tem_estoque_de_seguranca_mas_nao_ponto_de_pedido():
    r = calc(status="descontinuado")
    assert r["estoque_seguranca"] > 0 and np.isnan(r["ponto_pedido"])


# --- tabela completa por SKU, com dados pequenos ---
REF = pd.Timestamp("2025-06-30")
DIAS = pd.date_range(end=REF, periods=90)


def estoque_constante(sku, saldo):
    return pd.DataFrame({"sku": sku, "data": DIAS, "estoque_disponivel": saldo, "origem": "lido"})


def montar(skus, vendas, estoque, compras, campanhas=()):
    return calcular_parametros_por_sku(
        pd.DataFrame(skus, columns=["sku", "status", "fornecedor"]),
        pd.DataFrame(vendas, columns=["sku", "data", "unidades_vendidas", "receita"]).assign(
            data=lambda d: pd.to_datetime(d["data"])),
        pd.concat(estoque, ignore_index=True), compras, list(campanhas), NIVEIS, REF).set_index("sku")


def compras_de(sku, forn, lead_times):
    return pd.DataFrame([{"po_id": f"{sku}{i}", "sku": sku, "fornecedor": forn,
                          "data_pedido": pd.Timestamp("2025-01-01"),
                          "data_recebimento": pd.Timestamp("2025-01-01") + pd.Timedelta(days=lt)}
                         for i, lt in enumerate(lead_times)])


def test_tabela_completa_cobre_todos_os_casos():
    skus = [("ATIVO", "ativo", "F1"), ("SEMVENDA", "ativo", "F1"), ("RUPTURA", "ativo", "F1"),
            ("DESC", "descontinuado", "F1"), ("SEMCOMPRA", "ativo", "F9")]
    # ATIVO vende 1 por dia: demanda 1 e desvio 0. Receita grande -> classe A.
    vendas = [("ATIVO", d, 1, 1000.0) for d in DIAS] + [("DESC", d, 1, 1.0) for d in DIAS[-10:]]
    est = [estoque_constante(s, 50) for s in ("ATIVO", "SEMVENDA", "DESC", "SEMCOMPRA")] + \
          [estoque_constante("RUPTURA", 0)]
    compras = pd.concat([compras_de("ATIVO", "F1", [10, 10, 10, 10, 10]), compras_de("DESC", "F1", [10])])
    t = montar(skus, vendas, est, compras)

    a = t.loc["ATIVO"]
    assert a["classe"] == "A" and a["demanda_diaria"] == 1 and a["desvio_demanda"] == 0
    assert a["lead_time"] == 10 and a["fonte_lead_time"] == "sku"
    assert a["ponto_pedido"] == 10  # 1 * 10 + 0 (sem variação)

    s = t.loc["SEMVENDA"]  # dias válidos sem nenhuma venda: demanda zero conhecida
    assert s["classe"] == "C" and s["demanda_diaria"] == 0
    assert s["estoque_seguranca"] == 0 and s["ponto_pedido"] == 0 and s["fonte_lead_time"] == "fornecedor"

    r = t.loc["RUPTURA"]  # ruptura a janela toda: demanda DESCONHECIDA, nunca zero
    assert r["sem_dados_demanda"] and np.isnan(r["demanda_diaria"]) and r["demanda_diaria"] != 0
    assert np.isnan(r["estoque_seguranca"]) and np.isnan(r["ponto_pedido"])

    d = t.loc["DESC"]
    assert d["demanda_diaria"] == pytest.approx(10 / 90) and np.isnan(d["ponto_pedido"])

    c = t.loc["SEMCOMPRA"]  # fornecedor sem nenhum pedido recebido
    assert c["fonte_lead_time"] == "sem_dados" and np.isnan(c["lead_time"])
    assert np.isnan(c["estoque_seguranca"]) and np.isnan(c["ponto_pedido"])


def test_nivel_de_servico_vem_da_classe_abc():
    skus = [("G", "ativo", "F1"), ("P", "ativo", "F1")]
    vendas = [("G", REF, 1, 1000.0), ("P", REF, 1, 1.0)]
    est = [estoque_constante("G", 5), estoque_constante("P", 5)]
    t = montar(skus, vendas, est, compras_de("G", "F1", [3]))
    assert (t.loc["G", "classe"], t.loc["G", "nivel_servico"]) == ("A", 0.975)
    assert (t.loc["P", "classe"], t.loc["P", "nivel_servico"]) == ("C", 0.90)
