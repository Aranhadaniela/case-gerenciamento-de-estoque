"""Entradas e saídas das rotas do agente."""
from datetime import date
from typing import Literal

from pydantic import StrictBool

from app.esquemas.base import DataHora, Esquema


class PedidoDeRodada(Esquema):
    confirmo_envio_ia: StrictBool = False  # só true/false: "sim" ou 1 não valem como confirmação


class PassoDoAgente(Esquema):
    chamada: int
    ferramenta: str
    ok: bool
    resumo: str


class ItemDoRascunho(Esquema):
    id: str  # SKU#ordem
    sku: str
    descricao: str
    marca: str
    classe: Literal["A", "B", "C"]
    grupo: Literal["agora", "proximas"]
    quantidade_unidades: int
    caixas: int | None
    valor: float
    margem_protegida: float
    data_pedido: date
    chegada_prevista: date  # recalculada se a compra foi antecipada
    data_original: date
    chegada_original: date
    dias_antecipados: int
    custo_antecipacao: float
    data_estoque_acaba: date | None
    chega_depois_da_falta: bool


class RiscoDoApp(Esquema):
    """Escrito pelo código; o agente só escolheu o código."""
    id: str
    sku: str
    codigo: str
    texto: str


class Rascunho(Esquema):
    id: int
    rodada_id: int
    fornecedor: str
    nome_fornecedor: str
    status: Literal["pendente", "aprovado", "descartado", "substituido"]
    justificativa: str
    riscos: list[RiscoDoApp | str]  # texto solto: rodada antiga, escrito pela IA
    pedido_ao_fornecedor: Literal["nenhum", "antecipar_entrega"]
    data_pedido: date
    decidido_em: DataHora | None
    valor_total: float
    unidades_total: int
    custo_antecipacao_total: float
    itens: list[ItemDoRascunho]


class SugestaoSegurada(Esquema):
    id: str
    sku: str
    fornecedor: str
    classe: Literal["A", "B", "C"]
    grupo: Literal["agora", "proximas", "fora_do_orcamento"]
    quantidade_unidades: int
    valor: float
    data_limite: date
    data_estoque_acaba: date | None
    motivo: str


class RecomendacaoDeNivel(Esquema):
    """Os números vêm do simulador. Os parâmetros NÃO mudam sozinhos."""
    cenario: str
    justificativa: str
    niveis: dict[str, float]
    em_uso: bool
    niveis_em_uso: dict[str, float] | None = None  # na hora da preparação; vazio nas rodadas antigas
    justificativa_do_app: bool = False  # o código escreveu no lugar da IA, que se contradisse
    niveis_do_simulador: dict[str, float] | None = None  # o que o Simulador indica, só quando difere
    comparacao_com_o_simulador: list[str] = []  # escrita pelo código
    total: dict[str, float | None]
    diferenca_vs_em_uso: dict[str, float | None]
    compras_90_dias: dict[str, float | None]


class RodadaDoAgente(Esquema):
    id: int
    iniciada_em: DataHora
    duracao_segundos: float
    modelo: str
    status: Literal["concluida", "incompleta"]
    chamadas: int
    data_referencia: date
    resumo: str | None
    resumo_do_app: list[str] = []  # frases escritas pelo código; vazio nas rodadas antigas
    explicacao: str | None
    passos: list[PassoDoAgente]
    rascunhos: list[Rascunho]
    pendentes_anteriores: list[Rascunho]
    aprovados_anteriores: list[Rascunho]  # de rodadas anteriores, do mais recente para o mais antigo
    seguradas: list[SugestaoSegurada]
    recomendacao: RecomendacaoDeNivel | None
    ja_aprovadas: list[str]


class DecisaoDoRascunho(Esquema):
    status: Literal["aprovado", "descartado"]


class MensagemDoPedido(Esquema):
    texto: str
