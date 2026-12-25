"""Parâmetros editáveis. Percentuais são frações: 0,12 = 12%."""
import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.calculo.constantes import (CARACTERES_DE_CONTROLE, DATA_MAXIMA, DATA_MINIMA, MAX_CAMPANHAS, MAX_DINHEIRO,
                                    MAX_LIMITE_COBERTURA_DIAS, MAX_PERIODO_REVISAO_DIAS, MIN_DINHEIRO)


class NiveisServico(BaseModel):
    A: float = Field(ge=0.5, le=0.999)
    B: float = Field(ge=0.5, le=0.999)
    C: float = Field(ge=0.5, le=0.999)


class Campanha(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    inicio: date = Field(ge=DATA_MINIMA, le=DATA_MAXIMA)
    fim: date = Field(ge=DATA_MINIMA, le=DATA_MAXIMA)

    @field_validator("nome")
    @classmethod
    def nome_legivel(cls, nome: str) -> str:
        if not nome.strip() or re.search(CARACTERES_DE_CONTROLE, nome):
            raise ValueError("o nome da campanha está em branco ou tem caracteres invisíveis")
        return nome

    @model_validator(mode="after")
    def inicio_antes_do_fim(self):
        if not self.inicio < self.fim:
            raise ValueError("o início da campanha deve ser antes do fim")
        return self


class Parametros(BaseModel):
    orcamento_90_dias: float = Field(ge=MIN_DINHEIRO, le=MAX_DINHEIRO)
    custo_capital_ano: float = Field(ge=0, le=1)
    custo_armazenagem_mes: float = Field(ge=0, le=1)
    desconto_maximo: float = Field(ge=0, le=1)
    nivel_servico: NiveisServico
    limite_cobertura_dias: int = Field(gt=0, le=MAX_LIMITE_COBERTURA_DIAS)
    periodo_revisao_dias: int = Field(gt=0, le=MAX_PERIODO_REVISAO_DIAS)
    campanhas: list[Campanha] = Field(default=[], max_length=MAX_CAMPANHAS)

    model_config = ConfigDict(json_schema_extra={"examples": [{
        "orcamento_90_dias": 50000, "custo_capital_ano": 0.12, "custo_armazenagem_mes": 0.01,
        "desconto_maximo": 0.3, "nivel_servico": {"A": 0.98, "B": 0.95, "C": 0.9},
        "limite_cobertura_dias": 120, "periodo_revisao_dias": 14,
        "campanhas": [{"nome": "Campanha de exemplo", "inicio": "2026-11-20", "fim": "2026-11-30"}]}]})
