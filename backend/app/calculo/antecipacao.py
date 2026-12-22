"""Antecipação de uma compra: o pedido sai antes da data limite, na data do pedido de agora.

    nova chegada    = nova data do pedido + lead time (dias inteiros, já arredondado para cima)
    dias antecipados = data original do pedido - nova data do pedido
    custo           = valor * custo anual de manter estoque * dias antecipados / 365
    custo anual de manter = custo de capital ao ano + 12 * armazenagem ao mês

A quantidade e o valor não mudam.
"""
import pandas as pd

from app.calculo.constantes import DIAS_POR_ANO
from app.calculo.simulador import custo_anual_de_manter


def antecipar_compra(data_original: pd.Timestamp, data_pedido: pd.Timestamp, lead_dias: int, valor: float,
                     custo_capital_ano: float, custo_armazenagem_mes: float,
                     data_estoque_acaba: pd.Timestamp | None = None) -> dict:
    """`data_estoque_acaba` é o primeiro dia sem estoque sem contar esta compra (ou None)."""
    dias = max((data_original - data_pedido).days, 0)
    chegada = data_pedido + pd.Timedelta(days=int(lead_dias))
    custo = custo_anual_de_manter(valor, custo_capital_ano, custo_armazenagem_mes) * dias / DIAS_POR_ANO
    acaba = None if data_estoque_acaba is None or pd.isna(data_estoque_acaba) else data_estoque_acaba
    return {"data_original": data_original, "nova_data": data_pedido, "dias_antecipados": int(dias),
            "nova_chegada": chegada, "custo_antecipacao": float(custo),
            "chega_depois_da_falta": acaba is not None and acaba < chegada}
