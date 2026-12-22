"""Simulador: contas pequenas, fáceis de conferir à mão."""
import math

import pandas as pd
import pytest

from app.calculo.simulador import (NivelDeServicoInvalido, comparar_cenarios, custo_anual_de_manter,
                                   desvio_demanda_no_lead_time, falta_esperada_por_ciclo, frase_neutra,
                                   nome_do_nivel, reais, resumir_cenario, simular_cenario, validar_nivel)

DENSIDADE_ZERO = 0.3989422804  # 1 / raiz(2 * pi)


def sku(sku="A", classe="A", d=10.0, dd=3.0, L=4.0, dL=0.0, custo=5.0, preco=11.0):
    return {"sku": sku, "classe": classe, "demanda_diaria": d, "desvio_demanda": dd, "lead_time": L,
            "desvio_lead_time": dL, "custo_unitario": custo, "preco_venda": preco}


def simular(skus, nivel=0.9, revisao=365, cc=0.10, arm=0.01):
    niveis = nivel if isinstance(nivel, dict) else dict.fromkeys("ABC", nivel)
    return simular_cenario(pd.DataFrame(skus), niveis, cc, arm, revisao)


# --- fórmulas ---
def test_falta_esperada_com_z_zero_e_s_vezes_0_3989():
    assert falta_esperada_por_ciclo(0, 1) == pytest.approx(DENSIDADE_ZERO)
    assert falta_esperada_por_ciclo(0, 10) == pytest.approx(3.989422804)


def test_falta_esperada_com_z_1():
    # densidade(1) = 0,24197; 1 - acumulada(1) = 0,15866 -> 0,24197 - 0,15866 = 0,08332
    assert falta_esperada_por_ciclo(1, 1) == pytest.approx(0.0833155, abs=1e-6)
    assert falta_esperada_por_ciclo(1, 10) == pytest.approx(0.833155, abs=1e-5)


def test_desvio_no_lead_time_com_e_sem_variacao_do_atraso():
    assert desvio_demanda_no_lead_time(4, 3, 10, 0) == 6                       # raiz(4 * 9)
    assert desvio_demanda_no_lead_time(4, 3, 10, 1) == pytest.approx(math.sqrt(136))  # raiz(36 + 100)


def test_custo_anual_de_manter():
    assert custo_anual_de_manter(1000, 0.12, 0.01) == pytest.approx(240)  # 1000 * (0,12 + 12 * 0,01)


def test_nome_do_nivel_e_validacao():
    assert nome_do_nivel(0.975) == "97,5%" and nome_do_nivel(0.9) == "90%" and nome_do_nivel(0.999) == "99,9%"
    assert validar_nivel(0.5) == 0.5 and validar_nivel(0.999) == 0.999
    for invalido in (0.49, 0.9991, 1.0, 0.0):
        with pytest.raises(NivelDeServicoInvalido, match="entre 50% e 99,9%"):
            validar_nivel(invalido)


# --- um SKU, um cenário ---
def test_cenario_com_z_zero_conta_a_mao():
    # nível 50% -> z = 0. s = raiz(4 * 3²) = 6. Estoque de segurança 0. Falta/ciclo = 6 * 0,3989 = 2,3937
    # revisão 365 dias -> 1 ciclo por ano. Margem unitária 11 - 5 = 6. Margem perdida/ano = 2,3937 * 6 = 14,362
    r = simular([sku()], nivel=0.5).iloc[0]
    assert r["s"] == 6 and r["z"] == 0 and r["estoque_seguranca"] == 0 and r["capital"] == 0
    assert r["falta_por_ciclo"] == pytest.approx(6 * DENSIDADE_ZERO)
    assert r["ciclos_por_ano"] == 1 and r["margem_unitaria"] == 6
    assert r["margem_perdida_ano"] == pytest.approx(14.36, abs=0.01)


def test_cenario_97_5_conta_a_mao():
    # z(97,5%) = 1,95996; s = 6 -> estoque de segurança = 11,7598; capital = 58,799 (custo 5)
    # custo anual = 58,799 * (0,10 + 12 * 0,01) = 58,799 * 0,22 = 12,936
    r = simular([sku()], nivel=0.975).iloc[0]
    assert r["z"] == pytest.approx(1.95996, abs=1e-5)
    assert r["estoque_seguranca"] == pytest.approx(11.7598, abs=1e-3)
    assert r["capital"] == pytest.approx(58.799, abs=1e-2)
    assert r["custo_anual"] == pytest.approx(12.936, abs=1e-2)


def test_ciclos_por_ano_vem_do_periodo_de_revisao():
    # revisão de 73 dias -> 365 / 73 = 5 ciclos: a margem perdida anual é 5 vezes a de revisão 365
    um = simular([sku()], nivel=0.5, revisao=365).iloc[0]["margem_perdida_ano"]
    cinco = simular([sku()], nivel=0.5, revisao=73).iloc[0]
    assert cinco["ciclos_por_ano"] == 5 and cinco["margem_perdida_ano"] == pytest.approx(5 * um)


def test_nivel_maior_gera_mais_capital_e_menos_falta():
    anterior = None
    for nivel in (0.90, 0.95, 0.98, 0.99):
        r = simular([sku()], nivel=nivel).iloc[0]
        if anterior is not None:
            assert r["capital"] > anterior["capital"] and r["custo_anual"] > anterior["custo_anual"]
            assert r["falta_por_ciclo"] < anterior["falta_por_ciclo"]
            assert r["margem_perdida_ano"] < anterior["margem_perdida_ano"]
        anterior = r


def test_desvio_zero_da_tudo_zero_sem_erro():
    r = simular([sku(dd=0.0, dL=0.0), sku("B", d=0.0, dd=0.0, dL=0.0)], nivel=0.99)
    assert (r["s"] == 0).all() and (r["estoque_seguranca"] == 0).all() and (r["capital"] == 0).all()
    assert (r["falta_por_ciclo"] == 0).all() and (r["margem_perdida_ano"] == 0).all()


def test_margem_zero_ou_negativa_nao_conta_perda_mas_tem_capital():
    r = simular([sku("NEG", preco=4.0), sku("ZERO", preco=5.0), sku("POS", preco=11.0)], nivel=0.9).set_index("sku")
    assert r.loc["NEG", "margem_perdida_ano"] == 0 and r.loc["ZERO", "margem_perdida_ano"] == 0
    assert r.loc["NEG", "capital"] > 0 and r.loc["NEG", "falta_por_ciclo"] > 0
    assert r.loc["POS", "margem_perdida_ano"] > 0


def test_nivel_por_classe_igual_ao_geral_quando_a_b_c_sao_iguais():
    skus = [sku("A1", "A"), sku("B1", "B", d=5.0), sku("C1", "C", dL=1.0)]
    geral = simular(skus, nivel=0.95)
    por_classe = simular(skus, nivel={"A": 0.95, "B": 0.95, "C": 0.95})
    pd.testing.assert_frame_equal(geral, por_classe)
    assert resumir_cenario(geral) == resumir_cenario(por_classe)


def test_nivel_por_classe_usa_o_de_cada_classe():
    r = simular([sku("A1", "A"), sku("C1", "C")], nivel={"A": 0.99, "B": 0.95, "C": 0.90}).set_index("sku")
    assert r.loc["A1", "nivel"] == 0.99 and r.loc["C1", "nivel"] == 0.90
    assert r.loc["A1", "z"] > r.loc["C1", "z"]


def test_resumo_total_e_a_soma_das_classes():
    skus = [sku("A1", "A"), sku("B1", "B", d=5.0), sku("C1", "C", dL=1.0), sku("C2", "C", d=2.0)]
    resumo = resumir_cenario(simular(skus, nivel=0.95))
    for m in ("capital", "custo_anual", "falta_por_ciclo", "margem_perdida_ano"):
        assert resumo["total"][m] == pytest.approx(sum(c[m] for c in resumo["por_classe"].values()))
    assert resumo["total"]["skus"] == 4 and resumo["por_classe"]["C"]["skus"] == 2


def test_classe_sem_skus_aparece_zerada():
    resumo = resumir_cenario(simular([sku("A1", "A")], nivel=0.95))
    assert resumo["por_classe"]["B"]["capital"] == 0 and resumo["por_classe"]["B"]["skus"] == 0


# --- comparação com números redondos ---
def cenario(id_, capital, custo, perdida, niveis=None):
    bloco = {"capital": capital, "custo_anual": custo, "falta_por_ciclo": 0.0, "margem_perdida_ano": perdida, "skus": 1}
    return {"id": id_, "nome": id_, "niveis": niveis or {}, "resumo": {"total": bloco, "por_classe": {c: dict(bloco) for c in "ABC"}}}


def test_comparacao_protegida_extra_e_ganho_liquido_com_ordem_por_capital():
    cenarios = [cenario("c99", 160, 32, 28), cenario("ref", 100, 20, 50), cenario("c95", 150, 30, 30)]
    comp = comparar_cenarios(cenarios, "ref")
    assert [c["id"] for c in comp] == ["ref", "c95", "c99"]                       # ordenado por capital
    ref, c95, c99 = (c["total"] for c in comp)
    assert (ref["margem_protegida"], ref["custo_extra"], ref["ganho_liquido"]) == (0, 0, 0)
    assert (c95["margem_protegida"], c95["custo_extra"], c95["ganho_liquido"]) == (20, 10, 10)   # 50 - 30 ; 30 - 20
    assert (c99["margem_protegida"], c99["custo_extra"], c99["ganho_liquido"]) == (22, 12, 10)
    assert ref["ganho_vs_anterior"] is None and c95["ganho_vs_anterior"] == 10 and c99["ganho_vs_anterior"] == 0


def test_nivel_abaixo_de_90_fica_negativo_sem_virar_zero():
    cenarios = [cenario("ref", 100, 20, 50), cenario("c80", 80, 16, 80)]
    comp = comparar_cenarios(cenarios, "ref")
    assert comp[0]["id"] == "c80"
    t = comp[0]["total"]
    assert (t["margem_protegida"], t["custo_extra"], t["ganho_liquido"]) == (-30, -4, -26)   # 50 - 80 ; 16 - 20
    assert comp[1]["total"]["ganho_vs_anterior"] == 26                                        # 0 - (-26)


def test_comparacao_por_classe_usa_a_referencia_da_propria_classe():
    ref, outro = cenario("ref", 100, 20, 50), cenario("x", 150, 30, 30)
    outro["resumo"]["por_classe"]["A"]["margem_perdida_ano"] = 10
    comp = {c["id"]: c for c in comparar_cenarios([ref, outro], "ref")}
    assert comp["x"]["por_classe"]["A"]["margem_protegida"] == 40 and comp["x"]["por_classe"]["B"]["margem_protegida"] == 20


def test_frase_neutra_cita_o_de_maior_ganho_e_diz_que_e_estimativa():
    comp = comparar_cenarios([cenario("ref", 100, 20, 50), cenario("c95", 150, 30, 30), cenario("c99", 160, 32, 31)], "ref")
    frase = frase_neutra(comp, "ref")
    assert "c95" in frase and "R$ 10,00" in frase and "estimativa" in frase and "não uma previsão" in frase
    assert "recomend" in frase  # só para negar a recomendação
    assert "referência" not in frase
    sozinha = frase_neutra(comparar_cenarios([cenario("ref", 100, 20, 50), cenario("c80", 80, 16, 80)], "ref"), "ref")
    assert "o próprio cenário de referência" in sozinha


def test_formato_de_reais_com_sinal():
    assert reais(1234.5) == "R$ 1.234,50" and reais(-449.46) == "-R$ 449,46" and reais(-0.001) == "R$ 0,00"
