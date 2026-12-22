"""Resposta de GET /api/rupturas."""
from datetime import date
from typing import Literal

from app.esquemas.base import Esquema


class TotaisRuptura(Esquema):
    skus: int
    dias_ruptura: int
    dias_sem_estimativa: int
    dias_em_campanha: int
    unidades_perdidas: float
    receita_perdida: float
    margem_perdida: float


class ItemRuptura(Esquema):
    sku: str
    descricao: str
    categoria: str
    fornecedor: str
    classe: Literal["A", "B", "C"]
    dias_ruptura: int
    dias_sem_estimativa: int  # dias sem estimativa (poucos dias válidos em volta); não somam nas perdas
    dias_em_campanha: int
    unidades_perdidas: float
    receita_perdida: float
    margem_perdida: float
    margem_unitaria_negativa: bool


class Rupturas(Esquema):
    data_referencia: date
    periodo: Literal["90d", "historico"]
    totais: TotaisRuptura
    totais_filtro: TotaisRuptura
    itens: list[ItemRuptura]  # da maior para a menor receita perdida
    observacao: str
