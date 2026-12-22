"""Janela de 5 dias para os números ficarem pequenos (a janela real, 90, é só a constante)."""
import numpy as np
import pandas as pd

from app.calculo.demanda import calcular_demanda, intervalos_de_campanha, montar_janela

REF = pd.Timestamp("2025-06-05")  # janela de 5 dias: 01, 02, 03, 04 e 05 de junho


def dia(n):
    return pd.Timestamp(f"2025-06-{n:02d}")


def estoque(saldos, origem="lido", sku="A"):
    return pd.DataFrame({"sku": sku, "data": [dia(i + 1) for i in range(len(saldos))],
                         "estoque_disponivel": saldos, "origem": origem})


def vendas(unidades, sku="A"):
    """unidades = lista por dia (1 a 5); zero não vira linha, como no arquivo real."""
    linhas = [(sku, dia(i + 1), u, u * 1.0) for i, u in enumerate(unidades) if u > 0]
    return pd.DataFrame(linhas, columns=["sku", "data", "unidades_vendidas", "receita"])


def demanda(vend, est, campanhas=(), minimo=3):
    janela = montar_janela(["A"], vend, est, list(campanhas), REF, dias_janela=5)
    return calcular_demanda(janela, minimo_dias_validos=minimo).iloc[0]


def test_media_e_desvio_amostral_com_dias_sem_venda_como_zero():
    # vendas 2, 4, 0, 0, 4 -> média 2; desvios -> 0, 2, -2, -2, 2 -> soma dos quadrados 16 / (5-1) = 4 -> desvio 2
    r = demanda(vendas([2, 4, 0, 0, 4]), estoque([9, 9, 9, 9, 9]))
    assert r["dias_validos"] == 5
    assert r["demanda_diaria"] == 2 and r["desvio_demanda"] == 2


def test_dia_de_ruptura_fica_fora():
    # dia 3 termina com saldo 0 (ruptura): sai. Sobram 2, 4, 0, 4 -> média 2,5
    r = demanda(vendas([2, 4, 0, 0, 4]), estoque([9, 9, 0, 9, 9]))
    assert r["dias_validos"] == 4 and r["dias_ruptura"] == 1
    assert r["demanda_diaria"] == 2.5


def test_dia_ajustado_fica_fora_e_nao_conta_como_ruptura():
    est = estoque([9, 9, 0, 9, 9])
    est.loc[2, "origem"] = "ajustado"
    r = demanda(vendas([2, 4, 0, 0, 4]), est)
    assert r["dias_validos"] == 4 and r["dias_ajustados"] == 1 and r["dias_ruptura"] == 0


def test_dia_calculado_com_saldo_zero_e_ruptura():
    est = estoque([9, 9, 0, 9, 9])
    est.loc[2, "origem"] = "calculado"
    assert demanda(vendas([2, 4, 0, 0, 4]), est)["dias_ruptura"] == 1


def test_campanha_cadastrada_que_cai_na_janela_fica_fora():
    # campanha de 02 a 03/06 cadastrada: 2 dias fora. Sobram 2, 0, 4 -> média 2
    r = demanda(vendas([2, 4, 9, 0, 4]), estoque([9] * 5), campanhas=[(dia(2), dia(3))])
    assert r["dias_campanha"] == 2 and r["dias_validos"] == 3
    assert r["demanda_diaria"] == 2 * 3 / 3  # (2 + 0 + 4) / 3


def test_campanha_do_ano_anterior_tambem_fica_fora():
    # cadastrada em 03/06/2026 (futura): um ano antes = 03/06/2025, dentro da janela
    r = demanda(vendas([2, 4, 9, 0, 4]), estoque([9] * 5),
                campanhas=[(pd.Timestamp("2026-06-03"), pd.Timestamp("2026-06-03"))])
    assert r["dias_campanha"] == 1 and r["dias_validos"] == 4
    assert r["demanda_diaria"] == (2 + 4 + 0 + 4) / 4


def test_intervalos_de_campanha_traz_as_datas_e_um_ano_antes():
    out = intervalos_de_campanha([(pd.Timestamp("2026-08-10"), pd.Timestamp("2026-08-17"))])
    assert out == [(pd.Timestamp("2026-08-10"), pd.Timestamp("2026-08-17")),
                   (pd.Timestamp("2025-08-10"), pd.Timestamp("2025-08-17"))]


def test_pouco_historico_calcula_com_o_que_ha_e_marca():
    # só 2 dias válidos (< mínimo 3): calcula e marca
    r = demanda(vendas([2, 4, 0, 0, 0]), estoque([9, 9, 0, 0, 0]))
    assert r["dias_validos"] == 2 and r["pouco_historico"] and not r["sem_dados_demanda"]
    assert r["demanda_diaria"] == 3


def test_historico_suficiente_nao_marca():
    assert not demanda(vendas([1, 1, 1, 1, 1]), estoque([9] * 5))["pouco_historico"]


def test_um_unico_dia_valido_tem_desvio_zero():
    r = demanda(vendas([6, 0, 0, 0, 0]), estoque([9, 0, 0, 0, 0]))
    assert r["dias_validos"] == 1 and r["demanda_diaria"] == 6 and r["desvio_demanda"] == 0


def test_dias_validos_sem_nenhuma_venda_dao_demanda_zero_conhecida():
    r = demanda(vendas([0, 0, 0, 0, 0]), estoque([9] * 5))
    assert r["demanda_diaria"] == 0 and r["desvio_demanda"] == 0
    assert not r["sem_dados_demanda"]


def test_ruptura_na_janela_inteira_nao_tem_demanda_zero_e_sim_vazia():
    r = demanda(vendas([0, 0, 0, 0, 0]), estoque([0] * 5))
    assert r["dias_validos"] == 0 and r["sem_dados_demanda"]
    assert np.isnan(r["demanda_diaria"]) and np.isnan(r["desvio_demanda"])


def test_dias_sem_leitura_de_estoque_ficam_fora():
    # estoque só a partir do dia 3: dias 1 e 2 sem leitura
    est = estoque([9, 9, 9]).assign(data=[dia(3), dia(4), dia(5)])
    r = demanda(vendas([5, 5, 1, 1, 1]), est)
    assert r["dias_sem_leitura"] == 2 and r["dias_validos"] == 3 and r["demanda_diaria"] == 1


def test_sku_sem_nenhuma_linha_de_estoque_nao_tem_dados():
    r = demanda(vendas([1, 1, 1, 1, 1]), estoque([], sku="A").iloc[0:0])
    assert r["sem_dados_demanda"] and r["dias_validos"] == 0
