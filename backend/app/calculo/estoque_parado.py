"""Estoque parado. Cada SKU tem no máximo UM motivo, o primeiro que valer:

1. descontinuado com estoque
2. sem venda há 90 dias ou mais, com estoque (nunca vendeu também conta)
3. cobertura (estoque / demanda diária) acima do limite

Demanda desconhecida ou zero deixa a cobertura VAZIA (nunca zero, nunca infinito).
SKU ativo com estoque, sem motivo 2 e com cobertura vazia é "não avaliado".
"""
import numpy as np
import pandas as pd

from app.calculo.constantes import DIAS_ITEM_NOVO, DIAS_SEM_VENDA_PARADO

DESCONTINUADO = "descontinuado_com_estoque"
SEM_VENDA = "sem_venda_90_dias"
COBERTURA = "cobertura_acima_do_limite"
MOTIVOS = [DESCONTINUADO, SEM_VENDA, COBERTURA]
LIQUIDAR = "liquidar"
PAUSAR = "pausar_compras_e_avaliar_promocao"


def classificar_estoque_parado(skus: pd.DataFrame, estoque: pd.DataFrame, vendas: pd.DataFrame,
                               demanda: pd.DataFrame, data_ref: pd.Timestamp, limite_cobertura_dias: float,
                               desconto_maximo: float, custo_capital_ano: float,
                               custo_armazenagem_mes: float):
    """`skus`: sku, status, custo_unitario, preco_venda. `demanda`: sku, demanda_diaria (etapa 2).
    Devolve (detalhe, totais). O detalhe só tem SKUs parados ou "não avaliados"."""
    t = skus[["sku", "status", "custo_unitario", "preco_venda"]].copy()
    atual = estoque[estoque["data"] == data_ref].set_index("sku")["estoque_disponivel"]
    primeira = estoque.groupby("sku")["data"].min()
    ultima = vendas[vendas["unidades_vendidas"] > 0].groupby("sku")["data"].max()

    t["estoque_atual"] = t["sku"].map(atual).fillna(0).astype(int)  # sem leitura = sem estoque conhecido
    t["capital"] = t["estoque_atual"] * t["custo_unitario"]
    t["ultima_venda"] = pd.to_datetime(ultima.reindex(t["sku"]).set_axis(t.index))
    t["dias_sem_venda"] = (data_ref - t["ultima_venda"]).dt.days  # vazio = nunca vendeu
    t["demanda_diaria"] = t["sku"].map(demanda.set_index("sku")["demanda_diaria"])
    # Cobertura só existe com demanda positiva; senão fica vazia (NaN), sem dividir por zero.
    t["cobertura_dias"] = t["estoque_atual"] / t["demanda_diaria"].where(t["demanda_diaria"] > 0)
    dias_historico = (data_ref - pd.to_datetime(primeira.reindex(t["sku"]).set_axis(t.index))).dt.days
    t["item_novo"] = (dias_historico < DIAS_ITEM_NOVO).fillna(False).astype(bool)

    tem_estoque = t["estoque_atual"] > 0
    sem_venda = tem_estoque & (t["ultima_venda"].isna() | (t["dias_sem_venda"] >= DIAS_SEM_VENDA_PARADO))
    cobertura_alta = tem_estoque & (t["cobertura_dias"] > limite_cobertura_dias)  # no limite exato NÃO é parado
    t["motivo"] = np.select([tem_estoque & (t["status"] == "descontinuado"), sem_venda, cobertura_alta],
                            MOTIVOS, default="")
    nao_avaliado = (t["status"] == "ativo") & tem_estoque & (t["motivo"] == "") & t["cobertura_dias"].isna()
    t["situacao"] = np.select([t["motivo"] != "", nao_avaliado], ["parado", "nao_avaliado"], default="")

    # Excedente: motivos 1 e 2 = todo o estoque; motivo 3 = só o que passa do limite.
    excedente = pd.Series(np.nan, index=t.index)
    todo = t["motivo"].isin([DESCONTINUADO, SEM_VENDA])
    excedente[todo] = t.loc[todo, "estoque_atual"]
    alta = t["motivo"] == COBERTURA
    excedente[alta] = t.loc[alta, "estoque_atual"] - limite_cobertura_dias * t.loc[alta, "demanda_diaria"]
    t["excedente_unidades"] = excedente
    t["excedente_valor"] = t["excedente_unidades"] * t["custo_unitario"]

    parado = t["situacao"] == "parado"
    t["custo_anual_manter"] = (t["capital"] * (custo_capital_ano + 12 * custo_armazenagem_mes)).where(parado)
    t["acao_sugerida"] = np.select([t["motivo"].isin([DESCONTINUADO, SEM_VENDA]), alta], [LIQUIDAR, PAUSAR],
                                   default="")
    t["preco_minimo"] = (t["preco_venda"] * (1 - desconto_maximo)).where(parado)
    t["preco_minimo_abaixo_do_custo"] = parado & (t["preco_minimo"] < t["custo_unitario"])

    detalhe = t[t["situacao"] != ""].copy()
    detalhe["_ordem"] = (detalhe["situacao"] != "parado").astype(int)
    detalhe = (detalhe.sort_values(["_ordem", "excedente_valor", "capital"], ascending=[True, False, False])
               .drop(columns="_ordem").reset_index(drop=True))
    for coluna in ("motivo", "acao_sugerida"):
        detalhe[coluna] = detalhe[coluna].replace("", None)
    return detalhe, _totais(t, limite_cobertura_dias)


def _totais(t: pd.DataFrame, limite_cobertura_dias: float) -> dict:
    parados = t[t["situacao"] == "parado"]
    nao = t[t["situacao"] == "nao_avaliado"]
    por_motivo = {}
    for motivo in MOTIVOS:
        m = parados[parados["motivo"] == motivo]
        por_motivo[motivo] = {"skus": int(len(m)), "capital": float(m["capital"].sum()),
                              "excedente_valor": float(m["excedente_valor"].sum()),
                              "custo_anual_manter": float(m["custo_anual_manter"].sum())}
    return {
        "capital_estoque_total": float(t["capital"].sum()),
        "skus_parados": int(len(parados)),
        "capital_dos_skus_parados": float(parados["capital"].sum()),
        "excedente_total": float(parados["excedente_valor"].sum()),
        "custo_anual_manter": float(parados["custo_anual_manter"].sum()),
        "por_motivo": por_motivo,
        "skus_item_novo": int(parados["item_novo"].sum()),
        "nao_avaliados": {"skus": int(len(nao)), "capital": float(nao["capital"].sum())},
        "skus_preco_minimo_abaixo_do_custo": int(parados["preco_minimo_abaixo_do_custo"].sum()),
        "skus_com_estoque": int((t["estoque_atual"] > 0).sum()),
        "item_novo_com_estoque": {"skus": int((t["item_novo"] & (t["estoque_atual"] > 0)).sum()),
                                  "capital": float(t.loc[t["item_novo"], "capital"].sum())},
    }


def resumir_detalhe(detalhe: pd.DataFrame) -> dict:
    """Totais recalculados sobre uma lista (inteira ou filtrada) do detalhe: parados por motivo,
    não avaliados e decisões. Usado para `totais` e `totais_filtro`."""
    parados = detalhe[detalhe["situacao"] == "parado"]
    nao = detalhe[detalhe["situacao"] == "nao_avaliado"]
    por_motivo = {}
    for motivo in MOTIVOS:
        m = parados[parados["motivo"] == motivo]
        por_motivo[motivo] = {"skus": int(len(m)), "capital": float(m["capital"].sum()),
                              "excedente_valor": float(m["excedente_valor"].sum()),
                              "custo_anual_manter": float(m["custo_anual_manter"].sum())}
    decididos = int((parados["acao_status"] == "decidido").sum()) if "acao_status" in parados else 0
    return {
        "skus_parados": int(len(parados)),
        "capital_dos_skus_parados": float(parados["capital"].sum()),
        "excedente_total": float(parados["excedente_valor"].sum()),
        "custo_anual_manter": float(parados["custo_anual_manter"].sum()),
        "por_motivo": por_motivo,
        "skus_item_novo": int(parados["item_novo"].sum()),
        "capital_item_novo": float(parados.loc[parados["item_novo"], "capital"].sum()),
        "skus_preco_minimo_abaixo_do_custo": int(parados["preco_minimo_abaixo_do_custo"].sum()),
        "nao_avaliados": {"skus": int(len(nao)), "capital": float(nao["capital"].sum())},
        "decisoes": {"para_decidir": int(len(parados) - decididos), "decididos": decididos},
    }
