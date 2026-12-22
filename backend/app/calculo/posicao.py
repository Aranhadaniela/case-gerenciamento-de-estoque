"""Posição atual do estoque contra o ponto de pedido FIXO da etapa 2."""
import pandas as pd


def skus_no_ponto_de_pedido(parametros_sku: pd.DataFrame, estoque_atual: pd.Series,
                            abertos: pd.DataFrame) -> pd.DataFrame:
    """SKUs ativos, com ponto de pedido conhecido, cuja posição (estoque atual + pedidos em aberto)
    é menor ou igual ao ponto de pedido. Devolve sku, posicao e ponto_pedido.

    Não é o mesmo número do grupo "agora" das compras: lá o ponto do dia considera a previsão
    com campanhas, e o orçamento pode deixar itens de fora."""
    em_aberto = abertos.groupby("sku")["quantidade"].sum()
    p = parametros_sku[(parametros_sku["status"] == "ativo") & parametros_sku["ponto_pedido"].notna()
                       & parametros_sku["sku"].isin(estoque_atual.index)][["sku", "ponto_pedido"]].copy()
    p["posicao"] = p["sku"].map(estoque_atual).astype(float) + p["sku"].map(em_aberto).fillna(0.0)
    return p[p["posicao"] <= p["ponto_pedido"] + 1e-9].reset_index(drop=True)
