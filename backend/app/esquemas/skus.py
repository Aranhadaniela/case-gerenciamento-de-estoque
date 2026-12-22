"""Respostas de GET /api/skus e GET /api/skus/{sku}."""
from datetime import date
from typing import Literal

from app.esquemas.base import Esquema
from app.esquemas.compras import Sugestao
from app.esquemas.estoque_parado import StatusDecisao
from app.esquemas.visao_geral import MotivoParado

Classe = Literal["A", "B", "C"]


class SkuResumo(Esquema):
    sku: str
    descricao: str
    marca: str
    categoria: str
    fornecedor: str
    status: Literal["ativo", "descontinuado"]
    classe: Classe


class Cadastro(Esquema):
    sku: str
    descricao: str
    marca: str
    categoria: str
    status: Literal["ativo", "descontinuado"]
    fornecedor: str
    custo_unitario: float
    preco_venda: float
    unidade_compra: str
    moq: int


class PassoAbc(Esquema):
    janela_inicio: date
    janela_fim: date
    dias_janela: int
    receita_do_sku: float
    receita_total: float
    fracao_acumulada_antes: float
    corte_a: float
    corte_b: float
    classe: Classe


class DiasExcluidos(Esquema):
    """Cada dia excluído conta uma vez só, pelo primeiro motivo desta ordem: sem_leitura,
    ajustado, ruptura, campanha. A soma é igual a dias_na_janela - dias_validos."""
    sem_leitura: int
    ajustado: int
    ruptura: int
    campanha: int


class Periodo(Esquema):
    inicio: date
    fim: date


class PassoDemanda(Esquema):
    janela_inicio: date
    janela_fim: date
    dias_na_janela: int
    dias_validos: int
    dias_excluidos: DiasExcluidos
    campanhas_na_janela: list[Periodo]  # cadastradas e as mesmas datas um ano antes
    unidades_nos_dias_validos: float | None
    demanda_diaria: float | None
    desvio_demanda: float | None
    minimo_dias_validos: int
    pouco_historico: bool
    sem_dados_demanda: bool


class PassoLeadTime(Esquema):
    fonte: Literal["sku", "fornecedor", "sem_dados"]
    pedidos_sku: int
    pedidos_fornecedor: int
    minimo_pedidos_sku: int
    lead_times_do_sku_dias: list[int] | None  # só quando a fonte é o SKU
    lead_time: float | None
    desvio_lead_time: float | None


class PassoEstoqueSeguranca(Esquema):
    nivel_servico: float | None
    z: float | None
    demanda_diaria: float | None
    desvio_demanda: float | None
    lead_time: float | None
    desvio_lead_time: float | None
    parte_demanda: float | None  # lead_time * desvio_demanda²
    parte_lead_time: float | None  # demanda² * desvio_lead_time²
    estoque_seguranca: float | None


class PassoPontoPedido(Esquema):
    demanda_diaria: float | None
    lead_time: float | None
    estoque_seguranca: float | None
    ponto_pedido: float | None
    sem_ponto_porque: Literal["descontinuado", "sem_dados"] | None


class PassosDoCalculo(Esquema):
    abc: PassoAbc
    demanda: PassoDemanda
    lead_time: PassoLeadTime
    estoque_seguranca: PassoEstoqueSeguranca
    ponto_pedido: PassoPontoPedido


class PedidoAbertoSku(Esquema):
    po_id: str
    quantidade: int
    data_pedido: date
    chegada_prevista: date | None
    atrasado: bool


class SituacaoEstoque(Esquema):
    estoque_atual: int | None
    capital: float
    unidades_em_aberto: int
    pedidos_em_aberto: list[PedidoAbertoSku]
    posicao: float | None  # estoque atual + pedidos em aberto
    ponto_pedido: float | None
    no_ponto_de_pedido: bool | None
    cobertura_dias: float | None
    dias_sem_venda: int | None
    ultima_venda: date | None
    situacao: Literal["giro_normal", "parado", "nao_avaliado", "sem_estoque"]
    motivo_parado: MotivoParado | None
    decisao: StatusDecisao | None
    observacao_decisao: str | None


class ContaQuantidade(Esquema):
    """A conta da quantidade, até o arredondamento."""
    posicao: float
    ponto_pedido_do_dia: float
    lead_time_dias: int
    revisao_dias: int
    demanda_lead_time: float
    demanda_lead_time_mais_revisao: float
    estoque_seguranca: float
    quantidade_antes_do_arredondamento: float  # demanda + estoque de segurança - posição
    lote: int  # unidades (pedido mínimo x 12 se for caixa)
    pedido_minimo: int  # na unidade de compra
    unidade_compra: str
    quantidade_depois_do_arredondamento: int


class SugestaoDetalhada(Sugestao):
    conta: ContaQuantidade


class DiaSerie(Esquema):
    data: date
    estoque: int | None  # null antes da primeira leitura
    origem: Literal["lido", "calculado", "ajustado"] | None
    unidades_vendidas: int
    ruptura: bool
    campanha: bool


class DetalheSku(Esquema):
    data_referencia: date
    cadastro: Cadastro
    calculo: PassosDoCalculo
    situacao_estoque: SituacaoEstoque
    sugestoes_compra: list[SugestaoDetalhada]
    periodo_serie: Literal["90d", "historico"]
    serie_diaria: list[DiaSerie]
    observacao: str
