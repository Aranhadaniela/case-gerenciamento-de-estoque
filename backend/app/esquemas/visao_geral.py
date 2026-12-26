"""Resposta de GET /api/visao-geral."""
from datetime import date
from typing import Literal

from app.esquemas.base import Esquema

ParteDoCapital = Literal["giro_normal", "descontinuado_com_estoque", "sem_venda_90_dias",
                         "cobertura_acima_do_limite", "nao_avaliado"]
MotivoParado = Literal["descontinuado_com_estoque", "sem_venda_90_dias", "cobertura_acima_do_limite"]


class ParteCapital(Esquema):
    codigo: ParteDoCapital
    skus: int
    capital: float


class ItensNovos(Esquema):
    skus: int
    capital: float


class CapitalEmEstoque(Esquema):
    total: float
    partes: list[ParteCapital]  # sem sobreposição: a soma é igual ao total
    itens_novos: ItensNovos  # informação à parte: já está contado nas partes
    skus_sem_leitura: int  # sem leitura de estoque na data de referência: fora das partes e do total


class CapitalPorGrupo(Esquema):
    nome: str
    skus: int
    capital: float


class CapitalPorMotivo(Esquema):
    motivo: MotivoParado
    skus: int
    capital: float
    custo_anual_manter: float


class EstoqueParadoResumo(Esquema):
    skus_parados: int
    capital_parado: float
    capital_para_decidir: float  # parte de capital_parado: pendente + em_analise
    excedente_valor: float
    custo_anual_manter: float
    decididos: int
    para_decidir: int
    por_motivo: list[CapitalPorMotivo]
    por_categoria: list[CapitalPorGrupo]
    por_fornecedor: list[CapitalPorGrupo]


class RupturaPeriodo(Esquema):
    skus: int
    dias_ruptura: int
    dias_sem_estimativa: int
    unidades_perdidas: float
    receita_perdida: float
    margem_perdida: float


class RupturaResumo(Esquema):
    ultimos_90_dias: RupturaPeriodo
    historico: RupturaPeriodo
    observacao: str  # estimativa


class ComprasAgora(Esquema):
    """Só o que ainda falta aprovar. `ja_aprovadas`: compras do mesmo grupo que já estão em pedido aprovado."""
    sugestoes: int
    unidades: int
    valor: float
    data_limite: date | None
    chegam_depois_da_falta: int
    ja_aprovadas: int


class ComprasResumo(Esquema):
    orcamento: float
    valor_usado: float
    saldo: float
    necessidade_total: float
    agora: ComprasAgora
    proximas_sugestoes: int
    proximas_valor: float
    fora_sugestoes: int
    fora_valor: float
    observacao: str


class SkusNoPontoDePedido(Esquema):
    quantidade: int
    observacao: str


class VisaoGeral(Esquema):
    data_referencia: date
    skus: int
    capital_em_estoque: CapitalEmEstoque
    estoque_parado: EstoqueParadoResumo
    ruptura: RupturaResumo
    compras: ComprasResumo
    skus_no_ponto_de_pedido: SkusNoPontoDePedido
