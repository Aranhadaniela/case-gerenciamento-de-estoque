"""Resposta de GET /api/compras-sugeridas."""
from datetime import date
from typing import Literal

from app.esquemas.base import Aviso, Esquema

Grupo = Literal["agora", "proximas", "fora_do_orcamento"]
MotivoCompra = Literal["ponto_de_pedido", "reforco_estoque_seguranca"]
MotivoOrcamento = Literal["margem_negativa_ou_zero", "nao_cabe_no_saldo", "depende_da_compra_anterior"]
AlertaSugestao = Literal["lote_minimo_acima_da_cobertura", "chegada_apos_fim_do_estoque",
                         "margem_negativa_ou_zero", "pouco_historico"]
MotivoNaoAvaliado = Literal["sem_demanda_conhecida", "sem_lead_time", "sem_leitura_de_estoque"]


class ResumoGrupo(Esquema):
    sugestoes: int
    unidades: int
    valor: float


class Grupos(Esquema):
    agora: ResumoGrupo
    proximas: ResumoGrupo
    fora_do_orcamento: ResumoGrupo


class TotaisCompras(Esquema):
    """Geral: todos os campos. No filtro, orcamento, saldo e skus_* ficam null (o orçamento é um só)."""
    orcamento: float | None
    valor_usado: float  # agora + próximas
    saldo: float | None
    necessidade_total: float
    margem_protegida: float
    margem_em_risco: float
    sugestoes: int
    grupos: Grupos
    skus_todas_aprovadas: int | None = None
    skus_parte_aprovada: int | None = None
    skus_nenhuma_aprovada: int | None = None


class MotivoDaSugestao(Esquema):
    codigo: MotivoCompra
    posicao: float
    ponto_pedido: float
    lead_time_dias: int
    revisao_dias: int
    campanhas: list[str]


class Sugestao(Esquema):
    sku: str
    descricao: str
    categoria: str
    fornecedor: str
    classe: Literal["A", "B", "C"]
    grupo: Grupo
    ja_aprovada: bool  # está em um pedido aprovado com os dados e parâmetros atuais
    motivo_orcamento: MotivoOrcamento | None
    ordem_aprovacao: int | None
    data_limite: date  # data do pedido
    chegada_prevista: date
    data_estoque_acaba: date | None  # sem contar esta sugestão; None se não acabar no horizonte
    chega_depois_da_falta: bool
    quantidade_unidades: int
    caixas: int | None
    unidades_por_caixa: int | None
    unidade_compra: str
    valor: float
    unidades_protegidas: float
    margem_protegida: float
    prioridade: float
    motivo: MotivoDaSugestao
    alertas: list[AlertaSugestao]


class NaoAvaliadoCompra(Esquema):
    sku: str
    descricao: str
    motivos: list[MotivoNaoAvaliado]


class FatorCampanha(Esquema):
    nome: str
    inicio: date
    fim: date
    fator: float
    fator_bruto: float | None  # null quando a campanha não tem histórico (o fator vira 1)
    skus_na_conta: int
    sem_historico: bool


class PedidosEmAberto(Esquema):
    pedidos: int
    unidades: int
    valor: float
    atrasados: int


class ComprasSugeridas(Esquema):
    data_referencia: date
    totais: TotaisCompras
    totais_filtro: TotaisCompras
    sugestoes: list[Sugestao]
    nao_avaliados: list[NaoAvaliadoCompra]
    pedidos_aprovados_antes_da_mudanca: int  # aprovados que já não dá para ligar às sugestões
    fatores_campanha: list[FatorCampanha]
    alertas: list[Aviso]
    pedidos_em_aberto: PedidosEmAberto
    descontinuados_ignorados: int
    observacao: str
