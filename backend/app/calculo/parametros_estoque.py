"""Junta ABC, demanda, lead time, estoque de segurança e ponto de pedido: uma linha por SKU."""
import pandas as pd

from app.calculo.abc import classificar_abc
from app.calculo.demanda import calcular_demanda, montar_janela
from app.calculo.estoque_seguranca import calcular_estoque_e_ponto
from app.calculo.lead_time import calcular_lead_time


def montar_base_por_sku(skus: pd.DataFrame, vendas: pd.DataFrame, estoque: pd.DataFrame,
                        compras: pd.DataFrame, campanhas: list[tuple], data_ref: pd.Timestamp) -> pd.DataFrame:
    """ABC, demanda e lead time por SKU (tudo o que NÃO depende do nível de serviço)."""
    lista_skus = list(skus["sku"])
    abc = classificar_abc(lista_skus, vendas, data_ref)
    janela = montar_janela(lista_skus, vendas, estoque, campanhas, data_ref)
    demanda = calcular_demanda(janela)
    lead_time = calcular_lead_time(skus, compras)

    base = skus[["sku", "status", "fornecedor"]].merge(abc[["sku", "receita_180d", "classe"]], on="sku")
    base = base.merge(demanda, on="sku").merge(lead_time, on="sku")
    return base


def calcular_parametros_por_sku(skus: pd.DataFrame, vendas: pd.DataFrame, estoque: pd.DataFrame,
                                compras: pd.DataFrame, campanhas: list[tuple],
                                niveis_servico: dict[str, float], data_ref: pd.Timestamp) -> pd.DataFrame:
    """`niveis_servico` é {"A": 0,98, "B": 0,95, "C": 0,90}. `campanhas` é [(inicio, fim)]."""
    base = montar_base_por_sku(skus, vendas, estoque, compras, campanhas, data_ref)
    return aplicar_niveis_de_servico(base, niveis_servico)


def aplicar_niveis_de_servico(base: pd.DataFrame, niveis_servico: dict[str, float]) -> pd.DataFrame:
    """Dá o nível de cada classe a cada SKU e calcula estoque de segurança e ponto de pedido."""
    base = base.copy()
    base["nivel_servico"] = base["classe"].map(niveis_servico)
    return calcular_estoque_e_ponto(base)
