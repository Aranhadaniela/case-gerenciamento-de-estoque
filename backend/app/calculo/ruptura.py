"""Venda perdida por ruptura (ESTIMATIVA).

Para cada dia em que o estoque terminou em zero:
    demanda estimada = média das vendas nos dias VÁLIDOS do mesmo SKU entre 28 dias antes e
                       28 dias depois (nunca a demanda atual, para rupturas antigas)
    unidades perdidas = max(demanda estimada - vendido no dia, 0)
Com menos de 7 dias válidos nesse intervalo, o dia fica sem estimativa (vazio, não zero).
"""
import pandas as pd

from app.calculo.constantes import (JANELA_VENDA_PERDIDA_DIAS, MIN_DIAS_VALIDOS_VENDA_PERDIDA,
                                    RECENTE_VENDA_PERDIDA_DIAS)

OBSERVACAO = ("Estimativa: a demanda do dia de ruptura é a média local dos dias válidos (±28 dias). "
              "Rupturas em dias de campanha usam a demanda normal, então o valor fica SUBESTIMADO.")


def estimar_venda_perdida(grade: pd.DataFrame, janela_dias: int = JANELA_VENDA_PERDIDA_DIAS,
                          minimo_dias_validos: int = MIN_DIAS_VALIDOS_VENDA_PERDIDA) -> pd.DataFrame:
    """`grade` é a saída de montar_grade (todos os dias, completos, de cada SKU). Devolve uma
    linha por dia de ruptura: vendido, dias_validos_intervalo, demanda_estimada,
    unidades_perdidas, sem_estimativa e campanha."""
    g = grade.sort_values(["sku", "data"]).reset_index(drop=True)
    g["_unidades_validas"] = g["unidades_vendidas"].where(g["valido"], 0)
    g["_dia_valido"] = g["valido"].astype(int)

    largura = 2 * janela_dias + 1  # o dia de ruptura está no centro e nunca é válido
    por_sku = g.groupby("sku")
    for origem, destino in (("_unidades_validas", "_soma"), ("_dia_valido", "dias_validos_intervalo")):
        g[destino] = por_sku[origem].transform(lambda s: s.rolling(largura, center=True, min_periods=1).sum())

    r = g[g["ruptura"]].copy()
    r["sem_estimativa"] = r["dias_validos_intervalo"] < minimo_dias_validos
    r["demanda_estimada"] = (r["_soma"] / r["dias_validos_intervalo"].where(~r["sem_estimativa"]))
    r["unidades_perdidas"] = (r["demanda_estimada"] - r["unidades_vendidas"]).clip(lower=0)
    r = r.rename(columns={"unidades_vendidas": "vendido"})
    r["dias_validos_intervalo"] = r["dias_validos_intervalo"].astype(int)
    return r[["sku", "data", "vendido", "dias_validos_intervalo", "demanda_estimada",
              "unidades_perdidas", "sem_estimativa", "campanha"]].reset_index(drop=True)


def _agregar(dias: pd.DataFrame, precos: pd.DataFrame, sufixo: str) -> pd.DataFrame:
    g = dias.groupby("sku")
    r = pd.DataFrame({
        f"dias_ruptura{sufixo}": g.size(),
        f"dias_sem_estimativa{sufixo}": g["sem_estimativa"].sum().astype(int),
        f"dias_ruptura_em_campanha{sufixo}": g["campanha"].sum().astype(int),
        f"unidades_perdidas{sufixo}": g["unidades_perdidas"].sum(),  # dias sem estimativa não somam
    }).reindex(precos["sku"]).fillna(0)
    r = r.join(precos.set_index("sku")[["preco_venda", "custo_unitario"]])
    r[f"receita_perdida{sufixo}"] = r[f"unidades_perdidas{sufixo}"] * r["preco_venda"]
    r[f"margem_perdida{sufixo}"] = r[f"unidades_perdidas{sufixo}"] * (r["preco_venda"] - r["custo_unitario"])
    return r.drop(columns=["preco_venda", "custo_unitario"])


def resumir_venda_perdida(dias: pd.DataFrame, skus: pd.DataFrame, data_ref: pd.Timestamp,
                          recente_dias: int = RECENTE_VENDA_PERDIDA_DIAS):
    """Devolve (por_sku, totais). `skus` traz sku, preco_venda e custo_unitario (só os ativos
    devem ser passados). Receita perdida usa preco_venda; margem usa preco_venda - custo_unitario.
    `por_sku` só tem SKUs com pelo menos um dia de ruptura."""
    precos = skus[["sku", "preco_venda", "custo_unitario"]]
    inicio_recente = data_ref - pd.Timedelta(days=recente_dias - 1)
    historico = _agregar(dias, precos, "")
    recente = _agregar(dias[dias["data"] >= inicio_recente], precos, "_90d")
    por_sku = historico.join(recente).reset_index()
    contagens = [c for c in por_sku.columns if c.startswith("dias_")]
    por_sku[contagens] = por_sku[contagens].astype(int)
    por_sku["margem_unitaria_negativa"] = (precos["preco_venda"] < precos["custo_unitario"]).to_numpy()
    por_sku = por_sku[por_sku["dias_ruptura"] > 0].sort_values("margem_perdida", ascending=False,
                                                              ignore_index=True)

    def total(sufixo):
        return {
            "dias_ruptura": int(por_sku[f"dias_ruptura{sufixo}"].sum()),
            "dias_sem_estimativa": int(por_sku[f"dias_sem_estimativa{sufixo}"].sum()),
            "dias_ruptura_em_campanha": int(por_sku[f"dias_ruptura_em_campanha{sufixo}"].sum()),
            "unidades_perdidas": float(por_sku[f"unidades_perdidas{sufixo}"].sum()),
            "receita_perdida": float(por_sku[f"receita_perdida{sufixo}"].sum()),
            "margem_perdida": float(por_sku[f"margem_perdida{sufixo}"].sum()),
        }

    totais = {"historico": total(""), "ultimos_90_dias": total("_90d"),
              "skus_com_ruptura": int(len(por_sku)), "estimativa": True, "observacao": OBSERVACAO}
    return por_sku, totais


PERIODOS = ("90d", "historico")


def lista_do_periodo(por_sku: pd.DataFrame, periodo: str) -> pd.DataFrame:
    """Colunas padronizadas do período ('90d' ou 'historico'), só SKUs com ruptura nele, da maior
    para a menor receita perdida."""
    sufixo = "_90d" if periodo == "90d" else ""
    r = pd.DataFrame({
        "sku": por_sku["sku"],
        "dias_ruptura": por_sku[f"dias_ruptura{sufixo}"],
        "dias_sem_estimativa": por_sku[f"dias_sem_estimativa{sufixo}"],
        "dias_em_campanha": por_sku[f"dias_ruptura_em_campanha{sufixo}"],
        "unidades_perdidas": por_sku[f"unidades_perdidas{sufixo}"],
        "receita_perdida": por_sku[f"receita_perdida{sufixo}"],
        "margem_perdida": por_sku[f"margem_perdida{sufixo}"],
        "margem_unitaria_negativa": por_sku["margem_unitaria_negativa"]})
    r = r[r["dias_ruptura"] > 0]
    return r.sort_values(["receita_perdida", "sku"], ascending=[False, True], ignore_index=True)


def totalizar(lista: pd.DataFrame) -> dict:
    """Totais de uma lista (inteira ou filtrada) de lista_do_periodo."""
    return {"skus": int(len(lista)), "dias_ruptura": int(lista["dias_ruptura"].sum()),
            "dias_sem_estimativa": int(lista["dias_sem_estimativa"].sum()),
            "dias_em_campanha": int(lista["dias_em_campanha"].sum()),
            "unidades_perdidas": float(lista["unidades_perdidas"].sum()),
            "receita_perdida": float(lista["receita_perdida"].sum()),
            "margem_perdida": float(lista["margem_perdida"].sum())}
