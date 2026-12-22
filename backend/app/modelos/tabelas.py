"""Tabelas do banco (SQLAlchemy).

Valores em reais: Numeric(14, 4) (quatro casas para não arredondar custo unitário).
Percentuais: Numeric(6, 4), guardados como fração (0,12 = 12%).
Resultados de cálculo NUNCA são salvos aqui: são recalculados a cada consulta.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.banco import Base

DINHEIRO = Numeric(14, 4)
PERCENTUAL = Numeric(6, 4)


class FornecedorModelo(Base):
    __tablename__ = "fornecedores"

    fornecedor: Mapped[str] = mapped_column(String, primary_key=True)
    nome_fornecedor: Mapped[str] = mapped_column(String)


class SkuModelo(Base):
    __tablename__ = "skus"

    sku: Mapped[str] = mapped_column(String, primary_key=True)
    marca: Mapped[str] = mapped_column(String)
    descricao: Mapped[str] = mapped_column(String)
    categoria: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String)  # ativo | descontinuado
    custo_unitario: Mapped[Decimal] = mapped_column(DINHEIRO)  # por unidade
    preco_venda: Mapped[Decimal] = mapped_column(DINHEIRO)
    fornecedor: Mapped[str] = mapped_column(ForeignKey("fornecedores.fornecedor"))
    unidade_compra: Mapped[str] = mapped_column(String)  # un | cx 12 un
    moq: Mapped[int] = mapped_column(Integer)  # na unidade de compra


class VendaModelo(Base):
    __tablename__ = "vendas"

    sku: Mapped[str] = mapped_column(ForeignKey("skus.sku"), primary_key=True)
    data: Mapped[date] = mapped_column(primary_key=True)
    unidades_vendidas: Mapped[int] = mapped_column(Integer)
    receita: Mapped[Decimal] = mapped_column(DINHEIRO)


class EstoqueDiarioModelo(Base):
    __tablename__ = "estoque_diario"

    sku: Mapped[str] = mapped_column(ForeignKey("skus.sku"), primary_key=True)
    data: Mapped[date] = mapped_column(primary_key=True)
    estoque_disponivel: Mapped[int] = mapped_column(Integer)
    # lido: veio do arquivo | calculado: preenchido pela conta | ajustado: a conta deu
    # negativo e foi limitada a zero (dado inconsistente)
    origem: Mapped[str] = mapped_column(String)


class CompraModelo(Base):
    __tablename__ = "compras"

    po_id: Mapped[str] = mapped_column(String, primary_key=True)
    sku: Mapped[str] = mapped_column(ForeignKey("skus.sku"), primary_key=True)
    fornecedor: Mapped[str] = mapped_column(ForeignKey("fornecedores.fornecedor"))
    data_pedido: Mapped[date]
    data_recebimento: Mapped[date | None]  # vazio = pedido em aberto
    quantidade: Mapped[int] = mapped_column(Integer)  # sempre em unidades
    quantidade_original: Mapped[int] = mapped_column(Integer)
    unidade_original: Mapped[str] = mapped_column(String)


class ParametrosModelo(Base):
    """Uma linha só (id = 1)."""

    __tablename__ = "parametros"
    __table_args__ = (CheckConstraint("id = 1", name="parametros_linha_unica"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    orcamento_90_dias: Mapped[Decimal] = mapped_column(DINHEIRO)
    custo_capital_ano: Mapped[Decimal] = mapped_column(PERCENTUAL)
    custo_armazenagem_mes: Mapped[Decimal] = mapped_column(PERCENTUAL)
    desconto_maximo: Mapped[Decimal] = mapped_column(PERCENTUAL)
    nivel_servico_a: Mapped[Decimal] = mapped_column(PERCENTUAL)
    nivel_servico_b: Mapped[Decimal] = mapped_column(PERCENTUAL)
    nivel_servico_c: Mapped[Decimal] = mapped_column(PERCENTUAL)
    limite_cobertura_dias: Mapped[int] = mapped_column(Integer)
    periodo_revisao_dias: Mapped[int] = mapped_column(Integer)


class CampanhaModelo(Base):
    __tablename__ = "campanhas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String)
    inicio: Mapped[date]
    fim: Mapped[date]


class AcaoEstoqueParadoModelo(Base):
    """Sem chave estrangeira de propósito: uma nova carga de dados não pode apagar
    as decisões já registradas pelo time."""

    __tablename__ = "acoes_estoque_parado"

    sku: Mapped[str] = mapped_column(String, primary_key=True)
    status: Mapped[str] = mapped_column(String)  # pendente | em_analise | decidido
    observacao: Mapped[str] = mapped_column(String, default="")


class UltimaCargaModelo(Base):
    """Registro da última carga (uma linha, id = 1). Guarda só o que a leitura fez de ajuste,
    porque os arquivos não são guardados. Gravada na mesma transação dos dados."""

    __tablename__ = "ultima_carga"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    carregada_em: Mapped[datetime] = mapped_column(DateTime)
    arquivos: Mapped[list] = mapped_column(JSON)  # [{arquivo, linhas_lidas, linhas_gravadas}]
    ajustes: Mapped[list] = mapped_column(JSON)   # [{tipo, quantidade, explicacao}]
