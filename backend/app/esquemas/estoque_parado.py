"""Resposta de GET /api/estoque-parado e corpo do PUT."""
import re
from datetime import date
from typing import Literal

from pydantic import ConfigDict, Field, field_validator

from app.calculo.constantes import CARACTERES_DE_CONTROLE
from app.esquemas.base import Esquema
from app.esquemas.visao_geral import MotivoParado

StatusDecisao = Literal["pendente", "em_analise", "decidido"]
AcaoSugerida = Literal["liquidar", "pausar_compras_e_avaliar_promocao"]
MotivoNaoAvaliado = Literal["sem_demanda_conhecida", "demanda_zero"]


class Decisoes(Esquema):
    para_decidir: int  # pendente + em_analise
    decididos: int


class TotalPorMotivo(Esquema):
    skus: int
    capital: float
    excedente_valor: float
    custo_anual_manter: float


class NaoAvaliadosTotal(Esquema):
    skus: int
    capital: float


class TotaisParado(Esquema):
    skus_parados: int
    capital_dos_skus_parados: float
    excedente_total: float
    custo_anual_manter: float
    por_motivo: dict[MotivoParado, TotalPorMotivo]
    skus_item_novo: int
    capital_item_novo: float
    skus_preco_minimo_abaixo_do_custo: int
    nao_avaliados: NaoAvaliadosTotal
    decisoes: Decisoes
    capital_estoque_total: float | None = None  # só no total geral


class ItemParado(Esquema):
    sku: str
    descricao: str
    categoria: str
    fornecedor: str
    classe: Literal["A", "B", "C"]
    status_sku: Literal["ativo", "descontinuado"]
    motivo: MotivoParado
    cobertura_dias: float | None  # null se a demanda é desconhecida ou zero
    estoque_atual: int
    capital: float
    excedente_unidades: float
    excedente_valor: float
    custo_anual_manter: float
    acao_sugerida: AcaoSugerida
    custo_unitario: float
    preco_venda: float
    preco_minimo: float
    abaixo_do_custo: bool  # o preço mínimo (com o desconto máximo) fica abaixo do custo
    item_novo: bool
    dias_sem_venda: int | None
    ultima_venda: date | None
    decisao: StatusDecisao
    observacao_decisao: str


class ItemNaoAvaliado(Esquema):
    sku: str
    descricao: str
    categoria: str
    fornecedor: str
    classe: Literal["A", "B", "C"]
    motivo: MotivoNaoAvaliado
    estoque_atual: int
    capital: float
    item_novo: bool


class EstoqueParado(Esquema):
    data_referencia: date
    totais: TotaisParado
    totais_filtro: TotaisParado
    itens: list[ItemParado]
    nao_avaliados: list[ItemNaoAvaliado]


class DecisaoEntrada(Esquema):
    status: StatusDecisao
    observacao: str = Field(default="", max_length=2000)

    @field_validator("observacao")
    @classmethod
    def sem_controle(cls, texto: str) -> str:
        if re.search(CARACTERES_DE_CONTROLE, texto):
            raise ValueError("a observação tem caracteres invisíveis")
        return texto

    model_config = ConfigDict(json_schema_extra={"examples": [{"status": "em_analise",
                                                               "observacao": "Avaliar promoção"}]})


class DecisaoSalva(Esquema):
    sku: str
    status: StatusDecisao
    observacao: str
