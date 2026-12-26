"""Parâmetros na API. GET devolve tudo null com definidos=false se nada foi gravado."""
from datetime import date

from app.esquemas.base import Esquema
from app.esquemas.parametros import Parametros


# Sem os limites da entrada: a resposta mostra o que está gravado, mesmo que hoje fosse recusado.
class NiveisGravados(Esquema):
    A: float
    B: float
    C: float


class CampanhaGravada(Esquema):
    nome: str
    inicio: date
    fim: date


class ParametrosResposta(Esquema):
    definidos: bool
    orcamento_90_dias: float | None = None
    custo_capital_ano: float | None = None
    custo_armazenagem_mes: float | None = None
    desconto_maximo: float | None = None
    nivel_servico: NiveisGravados | None = None
    limite_cobertura_dias: int | None = None
    periodo_revisao_dias: int | None = None
    campanhas: list[CampanhaGravada] | None = None

    @classmethod
    def de(cls, p: Parametros | None) -> "ParametrosResposta":
        if p is None:
            return cls(definidos=False)
        return cls(definidos=True, **p.model_dump())
