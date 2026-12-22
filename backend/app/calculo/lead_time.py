"""Lead time (dias entre pedido e recebimento) e seu desvio, por SKU."""
import numpy as np
import pandas as pd

from app.calculo.constantes import MIN_PEDIDOS_LEAD_TIME_SKU


def lead_times_recebidos(compras: pd.DataFrame) -> pd.DataFrame:
    """Só pedidos já recebidos, com a coluna `lead_time` em dias."""
    recebidas = compras.dropna(subset=["data_recebimento"]).copy()
    recebidas["lead_time"] = (recebidas["data_recebimento"] - recebidas["data_pedido"]).dt.days
    return recebidas


def _resumo(recebidas: pd.DataFrame, chave: str, sufixo: str) -> pd.DataFrame:
    g = recebidas.groupby(chave)["lead_time"]
    r = pd.DataFrame({f"pedidos_{sufixo}": g.size(), f"lt_{sufixo}": g.mean(), f"dp_{sufixo}": g.std(ddof=1)})
    r.loc[r[f"pedidos_{sufixo}"] == 1, f"dp_{sufixo}"] = 0.0  # um pedido só: sem variação
    return r.reset_index()


def calcular_lead_time(skus: pd.DataFrame, compras: pd.DataFrame,
                       minimo_pedidos_sku: int = MIN_PEDIDOS_LEAD_TIME_SKU) -> pd.DataFrame:
    """Para cada SKU (colunas sku e fornecedor de `skus`) devolve lead_time,
    desvio_lead_time e fonte_lead_time:

    - "sku": o SKU tem `minimo_pedidos_sku` ou mais pedidos recebidos;
    - "fornecedor": senão, usa todos os pedidos recebidos do fornecedor;
    - "sem_dados": nem um nem outro. Lead time e desvio ficam vazios (NaN), não zero.
    """
    recebidas = lead_times_recebidos(compras)
    tabela = skus[["sku", "fornecedor"]].copy()
    tabela = tabela.merge(_resumo(recebidas, "sku", "sku"), on="sku", how="left")
    tabela = tabela.merge(_resumo(recebidas, "fornecedor", "forn"), on="fornecedor", how="left")

    usa_sku = tabela["pedidos_sku"].fillna(0) >= minimo_pedidos_sku
    usa_fornecedor = ~usa_sku & (tabela["pedidos_forn"].fillna(0) > 0)
    tabela["fonte_lead_time"] = np.select([usa_sku, usa_fornecedor], ["sku", "fornecedor"], "sem_dados")
    tabela["lead_time"] = np.select([usa_sku, usa_fornecedor], [tabela["lt_sku"], tabela["lt_forn"]], np.nan)
    tabela["desvio_lead_time"] = np.select([usa_sku, usa_fornecedor],
                                           [tabela["dp_sku"], tabela["dp_forn"]], np.nan)
    tabela["pedidos_sku"] = tabela["pedidos_sku"].fillna(0).astype(int)
    tabela["pedidos_fornecedor"] = tabela["pedidos_forn"].fillna(0).astype(int)
    return tabela[["sku", "lead_time", "desvio_lead_time", "fonte_lead_time",
                   "pedidos_sku", "pedidos_fornecedor"]]
