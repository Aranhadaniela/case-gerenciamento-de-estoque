"""Fator de aumento de demanda de cada campanha, estimado com o ANO ANTERIOR.

Por SKU: média de venda nos dias da campanha (do ano anterior) sem ruptura, comparada com a
média dos 28 dias VÁLIDOS mais recentes antes dela (válido = sem ruptura, sem ajuste, sem
leitura faltando e fora de qualquer campanha).

    fator = soma das médias na campanha / soma das médias normais   (mínimo 1)

Só entram SKUs com 28 dias válidos antes e pelo menos 7 dias da campanha sem ruptura.
"""
import pandas as pd

from app.calculo.constantes import (DIAS_VALIDOS_FATOR_CAMPANHA, FATOR_CAMPANHA_MINIMO,
                                    MIN_DIAS_CAMPANHA_SEM_RUPTURA)


def calcular_fatores(grade: pd.DataFrame, campanhas: list[tuple]) -> list[dict]:
    """`grade`: saída de montar_grade (todos os SKUs, todo o histórico). `campanhas`: lista de
    (nome, inicio, fim) das campanhas CADASTRADAS (futuras). Devolve um dict por campanha."""
    fatores = []
    for nome, inicio, fim in campanhas:
        ano_ant_ini = pd.Timestamp(inicio) - pd.DateOffset(years=1)
        ano_ant_fim = pd.Timestamp(fim) - pd.DateOffset(years=1)

        na_campanha = grade[(grade["data"] >= ano_ant_ini) & (grade["data"] <= ano_ant_fim)
                            & ~grade["ruptura"] & ~grade["ajustado"] & ~grade["sem_leitura"]]
        campanha = na_campanha.groupby("sku")["unidades_vendidas"].agg(dias_campanha="size", media_campanha="mean")

        antes = grade[(grade["data"] < ano_ant_ini) & grade["valido"]]
        normais = antes.groupby("sku").tail(DIAS_VALIDOS_FATOR_CAMPANHA)  # os 28 mais recentes
        normal = normais.groupby("sku")["unidades_vendidas"].agg(dias_normais="size", media_normal="mean")

        junto = campanha.join(normal, how="inner")
        elegiveis = junto[(junto["dias_normais"] >= DIAS_VALIDOS_FATOR_CAMPANHA)
                          & (junto["dias_campanha"] >= MIN_DIAS_CAMPANHA_SEM_RUPTURA)]
        soma_campanha = float(elegiveis["media_campanha"].sum())
        soma_normal = float(elegiveis["media_normal"].sum())

        sem_historico = elegiveis.empty or soma_normal <= 0
        bruto = None if sem_historico else soma_campanha / soma_normal
        fatores.append({
            "nome": nome, "inicio": pd.Timestamp(inicio), "fim": pd.Timestamp(fim),
            "fator": FATOR_CAMPANHA_MINIMO if sem_historico else max(bruto, FATOR_CAMPANHA_MINIMO),
            "fator_bruto": bruto, "skus_na_conta": int(len(elegiveis)), "sem_historico": bool(sem_historico),
        })
    return fatores
