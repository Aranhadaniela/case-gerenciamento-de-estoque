"""Classe ABC pela receita acumulada dos últimos JANELA_ABC_DIAS dias."""
import pandas as pd

from app.calculo.constantes import CORTE_ABC_A, CORTE_ABC_B, JANELA_ABC_DIAS

TOLERANCIA = 1e-9  # evita que 0,8 "virtual" (0,7999999...) mude a classe


def classificar_abc(skus: list[str], vendas: pd.DataFrame, data_ref: pd.Timestamp,
                    janela_dias: int = JANELA_ABC_DIAS) -> pd.DataFrame:
    """Devolve sku, receita_180d, fracao_acumulada_antes e classe (A/B/C).

    Regra: ordena do maior para o menor faturamento. Um SKU é A se a receita acumulada
    ANTES dele é menor que 80% do total; então quem cruza os 80% ainda é A. Do mesmo
    jeito para B (95%). SKU sem receita na janela é sempre C.
    """
    inicio = data_ref - pd.Timedelta(days=janela_dias - 1)
    recentes = vendas[(vendas["data"] >= inicio) & (vendas["data"] <= data_ref)]
    receita = recentes.groupby("sku")["receita"].sum().reindex(skus, fill_value=0.0)

    tabela = receita.rename("receita_180d").rename_axis("sku").reset_index()
    tabela = tabela.sort_values(["receita_180d", "sku"], ascending=[False, True], ignore_index=True)

    total = tabela["receita_180d"].sum()
    if total > 0:
        acumulado_antes = tabela["receita_180d"].cumsum() - tabela["receita_180d"]
        tabela["fracao_acumulada_antes"] = acumulado_antes / total
    else:  # ninguém vendeu: todos C (e evita dividir por zero)
        tabela["fracao_acumulada_antes"] = 1.0

    tabela["classe"] = "C"
    tabela.loc[tabela["fracao_acumulada_antes"] < CORTE_ABC_B - TOLERANCIA, "classe"] = "B"
    tabela.loc[tabela["fracao_acumulada_antes"] < CORTE_ABC_A - TOLERANCIA, "classe"] = "A"
    tabela.loc[tabela["receita_180d"] <= 0, "classe"] = "C"
    return tabela
