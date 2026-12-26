"""Resposta de GET /api/simulador."""
from datetime import date
from typing import Literal

from pydantic import field_validator

from app.esquemas.base import Aviso, Esquema
from app.esquemas.parametros import NiveisServico


class Diferenca(Esquema):
    """Cenário menos o cenário em uso."""
    capital: float
    margem_perdida_90d: float


class Metricas(Esquema):
    capital: float
    custo_anual: float
    falta_por_ciclo: float
    margem_perdida_ano: float
    margem_perdida_90d: float  # ano x 90 / 365
    skus: int
    margem_protegida: float
    custo_extra: float
    ganho_liquido: float
    ganho_vs_anterior: float | None
    diferenca_vs_em_uso: Diferenca


class Compras90Dias(Esquema):
    orcamento: float
    necessidade_total: float
    dentro_do_orcamento: float
    fora_do_orcamento: float
    saldo: float
    sugestoes: int
    sugestoes_dentro: int


class Cenario(Esquema):
    id: str
    tipo: Literal["uniforme", "por_classe", "informado"]
    niveis: NiveisServico
    em_uso: bool  # o nível por classe dos parâmetros atuais
    total: Metricas
    por_classe: dict[Literal["A", "B", "C"], Metricas]
    compras_90_dias: Compras90Dias

    @field_validator("niveis", mode="before")
    @classmethod
    def _niveis_nao_sao_gravados(cls, niveis):
        """A regra das casas decimais vale para o que se grava. O nível informado ao simulador pode ter
        mais casas, e já foi conferido por `validar_nivel`."""
        return NiveisServico.model_construct(**niveis) if isinstance(niveis, dict) else niveis


class MaiorGanho(Esquema):
    id: str
    ganho_liquido: float
    capital: float


class ParametrosUsados(Esquema):
    custo_capital_ano: float
    custo_armazenagem_mes: float
    periodo_revisao_dias: int
    orcamento_90_dias: float


class Simulador(Esquema):
    data_referencia: date
    skus_avaliados: int
    referencia: str
    em_uso: str
    parametros: ParametrosUsados
    cenarios: list[Cenario]  # em ordem de capital
    maior_ganho_liquido: MaiorGanho
    avisos: list[Aviso]
    premissas: list[Aviso]
    observacao: str
