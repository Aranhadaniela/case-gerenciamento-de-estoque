"""Base dos esquemas de resposta: nunca sai NaN, infinito, tipo do numpy nem Timestamp no JSON."""
import math
from datetime import date, datetime

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, model_validator


def limpar(valor):
    """NaN/infinito/NaT/NA -> None; numpy -> Python; Timestamp -> date. Percorre listas e dicionários."""
    if isinstance(valor, dict):
        return {k: limpar(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple, set)):
        return [limpar(v) for v in valor]
    if valor is None or valor is pd.NA or valor is pd.NaT:
        return None
    if isinstance(valor, pd.Timestamp):
        return valor.date()
    if isinstance(valor, np.bool_):
        return bool(valor)
    if isinstance(valor, np.integer):
        return int(valor)
    if isinstance(valor, (float, np.floating)):
        valor = float(valor)
        return None if math.isnan(valor) or math.isinf(valor) else valor
    if isinstance(valor, datetime):
        return valor
    return valor


class Esquema(BaseModel):
    """Todo esquema de resposta herda daqui."""

    model_config = ConfigDict(ser_json_inf_nan="null")

    @model_validator(mode="before")
    @classmethod
    def _limpar_entrada(cls, dados):
        return limpar(dados) if isinstance(dados, (dict, list)) else dados


class Aviso(Esquema):
    """Alerta, aviso ou premissa: `codigo` fixo para o frontend e `mensagem` pronta."""
    codigo: str
    mensagem: str
    sku: str | None = None


class ErroApi(Esquema):
    codigo: str
    mensagem: str
    detalhes: list | dict | None = None
