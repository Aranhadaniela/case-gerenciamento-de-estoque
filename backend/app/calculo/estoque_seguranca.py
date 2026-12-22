"""Estoque de segurança e ponto de pedido.

    z   = inversa da normal padrão do nível de serviço
    ES  = z * raiz(L * desvio_d² + d² * desvio_L²)
    PP  = d * L + ES
"""
from statistics import NormalDist

import numpy as np
import pandas as pd


def calcular_z(nivel_servico: float) -> float:
    """Nível de serviço (0,5 a 0,999) -> z. Ex.: 0,95 -> 1,645."""
    return NormalDist().inv_cdf(nivel_servico)


def estoque_seguranca(z, lead_time, desvio_demanda, demanda, desvio_lead_time):
    """Funciona com números ou com colunas do pandas."""
    return z * np.sqrt(lead_time * desvio_demanda ** 2 + demanda ** 2 * desvio_lead_time ** 2)


def ponto_de_pedido(demanda, lead_time, estoque_de_seguranca):
    return demanda * lead_time + estoque_de_seguranca


def calcular_estoque_e_ponto(base: pd.DataFrame) -> pd.DataFrame:
    """Recebe, por SKU: status, nivel_servico, demanda_diaria, desvio_demanda,
    sem_dados_demanda, lead_time, desvio_lead_time, fonte_lead_time.
    Devolve a mesma tabela com z, estoque_seguranca e ponto_pedido.

    Casos especiais (nesta ordem):
    1. sem demanda conhecida OU sem lead time: ES e ponto de pedido vazios (NaN);
    2. demanda 0 (dias válidos sem venda): ES = 0 e ponto de pedido = 0;
    3. descontinuado: o ponto de pedido fica vazio (nunca se compra), mas a demanda e o ES aparecem.
    """
    r = base.copy()
    r["z"] = r["nivel_servico"].map(calcular_z)
    es = estoque_seguranca(r["z"], r["lead_time"], r["desvio_demanda"], r["demanda_diaria"],
                           r["desvio_lead_time"])
    pp = ponto_de_pedido(r["demanda_diaria"], r["lead_time"], es)

    sem_conta = r["sem_dados_demanda"] | r["demanda_diaria"].isna() | r["lead_time"].isna()
    sem_vendas = ~sem_conta & (r["demanda_diaria"] == 0)
    es = es.mask(sem_conta, np.nan).mask(sem_vendas, 0.0)
    pp = pp.mask(sem_conta, np.nan).mask(sem_vendas, 0.0)
    pp = pp.mask(r["status"] == "descontinuado", np.nan)

    r["estoque_seguranca"] = es
    r["ponto_pedido"] = pp
    return r
