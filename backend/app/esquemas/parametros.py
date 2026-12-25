"""Parâmetros editáveis. Percentuais são frações: 0,12 = 12%."""
import math
from datetime import date
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, model_validator

# Limites das colunas (ver app/modelos/tabelas.py). Fora deles, o banco estoura ou arredonda sem avisar.
CASAS_GUARDADAS = 4                    # Numeric(14, 4) e Numeric(6, 4)
MAIOR_VALOR_EM_DINHEIRO = 9_999_999_999.9999
MAIOR_NUMERO_DE_DIAS = 2**31 - 1       # Integer

# Limites do cálculo (e não das colunas). Valem só na entrada: o que já está gravado é lido como está.
MAIOR_PERIODO_DE_REVISAO = 3650        # dias; valores enormes estouram as datas da simulação
PRIMEIRA_DATA_DE_CAMPANHA = date(2000, 1, 1)
ULTIMA_DATA_DE_CAMPANHA = date(2100, 12, 31)


def _e_sobra_de_representacao(valor: float, arredondado: float) -> bool:
    """99.9 / 100 dá 0.9990000000000001: é 0.999. A folga é de poucas unidades do último bit."""
    return abs(valor - arredondado) <= 8 * math.ulp(valor)


def _tirar_sobra(valor):
    """Antes de conferir os limites, para 0.9990000000000001 não passar de 0.999."""
    if isinstance(valor, float) and math.isfinite(valor):
        arredondado = round(valor, CASAS_GUARDADAS)
        if _e_sobra_de_representacao(valor, arredondado):
            return arredondado
    return valor


def _cabe_nas_casas(valor: float) -> float:
    arredondado = round(valor, CASAS_GUARDADAS)
    if not _e_sobra_de_representacao(valor, arredondado):
        raise ValueError(f"use no máximo {CASAS_GUARDADAS} casas decimais")
    return arredondado


Decimal4 = Annotated[float, BeforeValidator(_tirar_sobra), AfterValidator(_cabe_nas_casas)]


class NiveisServico(BaseModel):
    A: Decimal4 = Field(ge=0.5, le=0.999)
    B: Decimal4 = Field(ge=0.5, le=0.999)
    C: Decimal4 = Field(ge=0.5, le=0.999)


class Campanha(BaseModel):
    nome: str = Field(min_length=1)
    inicio: date = Field(ge=PRIMEIRA_DATA_DE_CAMPANHA, le=ULTIMA_DATA_DE_CAMPANHA)
    fim: date = Field(ge=PRIMEIRA_DATA_DE_CAMPANHA, le=ULTIMA_DATA_DE_CAMPANHA)

    @model_validator(mode="after")
    def inicio_antes_do_fim(self):
        if not self.inicio < self.fim:
            raise ValueError("o início da campanha deve ser antes do fim")
        return self


class Parametros(BaseModel):
    orcamento_90_dias: Decimal4 = Field(gt=0, le=MAIOR_VALOR_EM_DINHEIRO)
    custo_capital_ano: Decimal4 = Field(ge=0, le=1)
    custo_armazenagem_mes: Decimal4 = Field(ge=0, le=1)
    desconto_maximo: Decimal4 = Field(ge=0, le=1)
    nivel_servico: NiveisServico
    limite_cobertura_dias: int = Field(gt=0, le=MAIOR_NUMERO_DE_DIAS)
    periodo_revisao_dias: int = Field(gt=0, le=MAIOR_PERIODO_DE_REVISAO)
    campanhas: list[Campanha] = []

    model_config = ConfigDict(json_schema_extra={"examples": [{
        "orcamento_90_dias": 50000, "custo_capital_ano": 0.12, "custo_armazenagem_mes": 0.01,
        "desconto_maximo": 0.3, "nivel_servico": {"A": 0.98, "B": 0.95, "C": 0.9},
        "limite_cobertura_dias": 120, "periodo_revisao_dias": 14,
        "campanhas": [{"nome": "Campanha de exemplo", "inicio": "2026-11-20", "fim": "2026-11-30"}]}]})
