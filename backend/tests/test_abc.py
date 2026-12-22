import pandas as pd

from app.calculo.abc import classificar_abc

REF = pd.Timestamp("2025-06-30")


def vendas(linhas):
    df = pd.DataFrame(linhas, columns=["sku", "data", "receita"])
    df["data"] = pd.to_datetime(df["data"])
    return df


def classes(tabela):
    return dict(zip(tabela["sku"], tabela["classe"]))


def test_cortes_80_95_com_quem_cruza_sendo_a():
    # total 100: X=60 (antes 0%) -> A | Y=25 (antes 60%) cruza os 80% -> A | Z=10 (antes 85%) -> B | W=5 (antes 95%) -> C
    v = vendas([("X", "2025-06-01", 60), ("Y", "2025-06-01", 25), ("Z", "2025-06-01", 10), ("W", "2025-06-01", 5)])
    t = classificar_abc(["X", "Y", "Z", "W"], v, REF)
    assert classes(t) == {"X": "A", "Y": "A", "Z": "B", "W": "C"}
    assert list(t["fracao_acumulada_antes"].round(2)) == [0.0, 0.6, 0.85, 0.95]


def test_exatamente_80_por_cento_acumulado_fecha_o_A():
    # X=80 chega a exatamente 80%; Y começa em 80% -> já é B
    v = vendas([("X", "2025-06-01", 80), ("Y", "2025-06-01", 15), ("Z", "2025-06-01", 5)])
    assert classes(classificar_abc(["X", "Y", "Z"], v, REF)) == {"X": "A", "Y": "B", "Z": "C"}


def test_so_conta_os_ultimos_180_dias():
    # 2025-06-30 menos 179 dias = 2025-01-02. A venda de 2025-01-01 fica de fora.
    v = vendas([("X", "2025-01-01", 1000), ("X", "2025-01-02", 10), ("Y", "2025-06-30", 20)])
    t = classificar_abc(["X", "Y"], v, REF).set_index("sku")
    assert t.loc["X", "receita_180d"] == 10 and t.loc["Y", "receita_180d"] == 20


def test_sku_sem_receita_e_classe_c():
    v = vendas([("X", "2025-06-01", 50)])
    assert classes(classificar_abc(["X", "SemVenda"], v, REF)) == {"X": "A", "SemVenda": "C"}


def test_ninguem_vendeu_todos_c_sem_dividir_por_zero():
    t = classificar_abc(["X", "Y"], vendas([]), REF)
    assert set(t["classe"]) == {"C"}


def test_empate_usa_o_codigo_do_sku_para_ser_estavel():
    v = vendas([("B", "2025-06-01", 10), ("A", "2025-06-01", 10)])
    assert list(classificar_abc(["B", "A"], v, REF)["sku"]) == ["A", "B"]
