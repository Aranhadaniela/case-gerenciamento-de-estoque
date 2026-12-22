"""Simulador de nível de serviço (comparação de cenários).

Por SKU e cenário:
    s            = raiz( L * desvio_d² + d² * desvio_L² )     desvio da demanda no lead time
    estoque seg. = z * s          capital = estoque de segurança * custo_unitario
    custo anual  = capital * (custo de capital ao ano + 12 * armazenagem ao mês)
    falta/ciclo  = s * ( densidade(z) - z * (1 - acumulada(z)) )      unidades, normal padrão
    margem perdida/ano = falta/ciclo * (365 / período de revisão) * margem unitária (0 se margem <= 0)

PREMISSAS: demanda e atrasos seguem a distribuição normal; o resultado anual usa a demanda sem
campanhas; o capital é só o do estoque de segurança; a margem perdida é uma ESTIMATIVA para
comparar cenários, não uma previsão.
"""
from statistics import NormalDist

import numpy as np
import pandas as pd

from app.calculo.constantes import DIAS_POR_ANO, NIVEL_MAXIMO, NIVEL_MINIMO
from app.calculo.estoque_seguranca import calcular_z

NORMAL = NormalDist()
CLASSES = ["A", "B", "C"]
METRICAS = ["capital", "custo_anual", "falta_por_ciclo", "margem_perdida_ano"]


def validar_nivel(nivel: float) -> float:
    if not NIVEL_MINIMO <= nivel <= NIVEL_MAXIMO:
        raise NivelDeServicoInvalido()
    return nivel


def nome_do_nivel(nivel: float) -> str:
    """0,975 -> '97,5%'; 0,9 -> '90%'."""
    return f"{round(nivel * 100, 4):g}%".replace(".", ",")


class NivelDeServicoInvalido(ValueError):
    def __init__(self):
        super().__init__(f"O nível de serviço deve estar entre {nome_do_nivel(NIVEL_MINIMO)} e {nome_do_nivel(NIVEL_MAXIMO)}.")


def desvio_demanda_no_lead_time(lead_time, desvio_demanda, demanda, desvio_lead_time):
    """s: funciona com números ou colunas do pandas."""
    return np.sqrt(lead_time * desvio_demanda ** 2 + demanda ** 2 * desvio_lead_time ** 2)


def falta_esperada_por_ciclo(z, s):
    """Perda esperada da normal padrão, em unidades: s * (densidade(z) - z * (1 - acumulada(z)))."""
    if isinstance(z, pd.Series):
        densidade, acumulada = z.map(NORMAL.pdf), z.map(NORMAL.cdf)
    else:
        densidade, acumulada = NORMAL.pdf(z), NORMAL.cdf(z)
    return s * (densidade - z * (1 - acumulada))


def custo_anual_de_manter(capital, custo_capital_ano: float, custo_armazenagem_mes: float):
    return capital * (custo_capital_ano + 12 * custo_armazenagem_mes)


def simular_cenario(avaliados: pd.DataFrame, niveis: dict[str, float], custo_capital_ano: float,
                    custo_armazenagem_mes: float, revisao_dias: float) -> pd.DataFrame:
    """Uma linha por SKU. `avaliados` precisa de: sku, classe, demanda_diaria, desvio_demanda,
    lead_time, desvio_lead_time, custo_unitario, preco_venda. `niveis` = {"A": ..., "B": ..., "C": ...}."""
    r = avaliados[["sku", "classe", "demanda_diaria", "desvio_demanda", "lead_time", "desvio_lead_time",
                   "custo_unitario", "preco_venda"]].copy().reset_index(drop=True)
    r["nivel"] = r["classe"].map(niveis)
    r["z"] = r["nivel"].map(calcular_z)
    r["s"] = desvio_demanda_no_lead_time(r["lead_time"], r["desvio_demanda"], r["demanda_diaria"],
                                         r["desvio_lead_time"])
    r["estoque_seguranca"] = r["z"] * r["s"]
    r["capital"] = r["estoque_seguranca"] * r["custo_unitario"]
    r["custo_anual"] = custo_anual_de_manter(r["capital"], custo_capital_ano, custo_armazenagem_mes)
    r["falta_por_ciclo"] = falta_esperada_por_ciclo(r["z"], r["s"])
    r["ciclos_por_ano"] = DIAS_POR_ANO / revisao_dias
    r["margem_unitaria"] = r["preco_venda"] - r["custo_unitario"]
    r["margem_perdida_ano"] = (r["falta_por_ciclo"] * r["ciclos_por_ano"]
                               * r["margem_unitaria"].clip(lower=0))  # margem <= 0 não conta como perda
    return r


def resumir_cenario(por_sku: pd.DataFrame) -> dict:
    """Totais e divisão por classe ABC (as três classes sempre aparecem)."""
    def somar(df):
        return {m: float(df[m].sum()) for m in METRICAS} | {"skus": int(len(df))}
    return {"total": somar(por_sku),
            "por_classe": {c: somar(por_sku[por_sku["classe"] == c]) for c in CLASSES}}


def _comparar(bloco: dict, referencia: dict, anterior: dict | None) -> dict:
    """Acrescenta margem protegida, custo extra e ganho líquido (em relação à referência) e o
    ganho em relação ao cenário anterior na ordem. Valores negativos são mantidos."""
    protegida = referencia["margem_perdida_ano"] - bloco["margem_perdida_ano"]
    extra = bloco["custo_anual"] - referencia["custo_anual"]
    ganho = protegida - extra
    return bloco | {"margem_protegida": protegida, "custo_extra": extra, "ganho_liquido": ganho,
                    "ganho_vs_anterior": None if anterior is None else ganho - anterior["ganho_liquido"]}


def comparar_cenarios(cenarios: list[dict], id_referencia: str) -> list[dict]:
    """`cenarios`: [{"id", "nome", "niveis", "resumo": resumir_cenario(...)}]. Ordena por capital e
    compara cada um com a referência (o de 90% para todos)."""
    ordem = sorted(cenarios, key=lambda c: (c["resumo"]["total"]["capital"], c["id"]))
    ref = next(c for c in cenarios if c["id"] == id_referencia)["resumo"]
    saida, anterior = [], None
    for c in ordem:
        total = _comparar(c["resumo"]["total"], ref["total"], anterior["total"] if anterior else None)
        por_classe = {k: _comparar(v, ref["por_classe"][k], anterior["por_classe"][k] if anterior else None)
                      for k, v in c["resumo"]["por_classe"].items()}
        anterior = {"total": total, "por_classe": por_classe}
        saida.append({"id": c["id"], "nome": c["nome"], "niveis": c["niveis"],
                      "total": total, "por_classe": por_classe})
    return saida


def reais(valor: float) -> str:
    """1234.5 -> 'R$ 1.234,50'."""
    texto = f"R$ {abs(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-{texto}" if valor < 0 and round(valor, 2) != 0 else texto


def frase_neutra(comparacao: list[dict], id_referencia: str) -> str:
    """Só informa qual cenário teve o maior ganho líquido estimado, sem recomendar."""
    melhor = max(comparacao, key=lambda c: c["total"]["ganho_liquido"])  # empate: o de menor capital
    t = melhor["total"]
    extra = " (o próprio cenário de referência)" if melhor["id"] == id_referencia else ""
    return (f"Entre os cenários simulados, o de maior ganho líquido estimado é {melhor['nome']}{extra}: "
            f"ganho de {reais(t['ganho_liquido'])} por ano em relação a 90%, com {reais(t['capital'])} "
            f"de capital em estoque de segurança. É uma estimativa para comparar cenários, não uma previsão "
            f"nem uma recomendação.")
