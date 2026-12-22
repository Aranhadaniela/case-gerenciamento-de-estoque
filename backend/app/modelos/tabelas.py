"""Tabelas do banco (SQLAlchemy).

Valores em reais: Numeric(14, 4) (quatro casas para não arredondar custo unitário).
Percentuais: Numeric(6, 4), guardados como fração (0,12 = 12%).
Resultados de cálculo NUNCA são salvos aqui: são recalculados a cada consulta.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.banco import Base

DINHEIRO = Numeric(14, 4)
PERCENTUAL = Numeric(6, 4)


def _fk(colunas: list[str], alvo: str) -> ForeignKeyConstraint:
    """Chave estrangeira composta, sempre com exclusão em cascata."""
    tabela, *_ = alvo.split(".")
    return ForeignKeyConstraint(colunas, [f"{tabela}.{c}" for c in alvo.split(".")[1:]], ondelete="CASCADE")


def _do_conjunto(**opcoes):
    return mapped_column(ForeignKey("conjuntos_dados.id", ondelete="CASCADE"), **opcoes)


def _do_espaco(**opcoes):
    return mapped_column(ForeignKey("espacos.id", ondelete="CASCADE"), **opcoes)


# ------------------------------------------------------------------ espaços por visitante

class ConjuntoDadosModelo(Base):
    """Um conjunto de CSVs carregado. O envio cria um novo e apaga o anterior na mesma transação."""

    __tablename__ = "conjuntos_dados"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class EspacoModelo(Base):
    """O espaço de um visitante."""

    __tablename__ = "espacos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codigo_hash: Mapped[str] = mapped_column(String(64), unique=True)  # SHA-256 do cookie
    # vazio = ainda não enviou CSVs (só parâmetros)
    conjunto_id: Mapped[int | None] = mapped_column(ForeignKey("conjuntos_dados.id"), index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ultimo_uso: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class TravaModelo(Base):
    """Marca de "em andamento" (envio de dados), por espaço. Vale entre processos e vence
    sozinha."""

    __tablename__ = "travas"

    espaco_id: Mapped[int] = _do_espaco(primary_key=True)
    tipo: Mapped[str] = mapped_column(String, primary_key=True)  # envio
    dono: Mapped[str] = mapped_column(String)
    vence_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# ------------------------------------------------------------------ dados (um conjunto)


class FornecedorModelo(Base):
    __tablename__ = "fornecedores"

    conjunto_id: Mapped[int] = _do_conjunto(primary_key=True)
    fornecedor: Mapped[str] = mapped_column(String, primary_key=True)
    nome_fornecedor: Mapped[str] = mapped_column(String)


class SkuModelo(Base):
    __tablename__ = "skus"
    __table_args__ = (_fk(["conjunto_id", "fornecedor"], "fornecedores.conjunto_id.fornecedor"),
                      Index("skus_fornecedor", "conjunto_id", "fornecedor"))

    conjunto_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String, primary_key=True)
    marca: Mapped[str] = mapped_column(String)
    descricao: Mapped[str] = mapped_column(String)
    categoria: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String)  # ativo | descontinuado
    custo_unitario: Mapped[Decimal] = mapped_column(DINHEIRO)  # por unidade
    preco_venda: Mapped[Decimal] = mapped_column(DINHEIRO)
    fornecedor: Mapped[str] = mapped_column(String)
    unidade_compra: Mapped[str] = mapped_column(String)  # un | cx 12 un
    moq: Mapped[int] = mapped_column(Integer)  # na unidade de compra


class VendaModelo(Base):
    __tablename__ = "vendas"
    __table_args__ = (_fk(["conjunto_id", "sku"], "skus.conjunto_id.sku"),)

    conjunto_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String, primary_key=True)
    data: Mapped[date] = mapped_column(primary_key=True)
    unidades_vendidas: Mapped[int] = mapped_column(Integer)
    receita: Mapped[Decimal] = mapped_column(DINHEIRO)


class EstoqueDiarioModelo(Base):
    __tablename__ = "estoque_diario"
    __table_args__ = (_fk(["conjunto_id", "sku"], "skus.conjunto_id.sku"),)

    conjunto_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String, primary_key=True)
    data: Mapped[date] = mapped_column(primary_key=True)
    estoque_disponivel: Mapped[int] = mapped_column(Integer)
    # lido: veio do arquivo | calculado: preenchido pela conta | ajustado: a conta deu
    # negativo e foi limitada a zero (dado inconsistente)
    origem: Mapped[str] = mapped_column(String)


class CompraModelo(Base):
    __tablename__ = "compras"
    __table_args__ = (_fk(["conjunto_id", "sku"], "skus.conjunto_id.sku"),
                      _fk(["conjunto_id", "fornecedor"], "fornecedores.conjunto_id.fornecedor"),
                      Index("compras_sku", "conjunto_id", "sku"),
                      Index("compras_fornecedor", "conjunto_id", "fornecedor"))

    conjunto_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    po_id: Mapped[str] = mapped_column(String, primary_key=True)
    sku: Mapped[str] = mapped_column(String, primary_key=True)
    fornecedor: Mapped[str] = mapped_column(String)
    data_pedido: Mapped[date]
    data_recebimento: Mapped[date | None]  # vazio = pedido em aberto
    quantidade: Mapped[int] = mapped_column(Integer)  # sempre em unidades
    quantidade_original: Mapped[int] = mapped_column(Integer)
    unidade_original: Mapped[str] = mapped_column(String)


class ParametrosModelo(Base):
    """Uma linha por espaço."""

    __tablename__ = "parametros"

    espaco_id: Mapped[int] = _do_espaco(primary_key=True)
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
    espaco_id: Mapped[int] = _do_espaco(index=True)
    nome: Mapped[str] = mapped_column(String)
    inicio: Mapped[date]
    fim: Mapped[date]


class AcaoEstoqueParadoModelo(Base):
    """Sem chave estrangeira de propósito: uma nova carga de dados não pode apagar
    as decisões já registradas pelo time."""

    __tablename__ = "acoes_estoque_parado"

    espaco_id: Mapped[int] = _do_espaco(primary_key=True)
    sku: Mapped[str] = mapped_column(String, primary_key=True)
    status: Mapped[str] = mapped_column(String)  # pendente | em_analise | decidido
    observacao: Mapped[str] = mapped_column(String, default="")


class UltimaCargaModelo(Base):
    """Registro da carga de um conjunto (uma linha por conjunto). Guarda só o que a leitura fez de ajuste,
    porque os arquivos não são guardados. Gravada na mesma transação dos dados."""

    __tablename__ = "ultima_carga"

    conjunto_id: Mapped[int] = _do_conjunto(primary_key=True)
    carregada_em: Mapped[datetime] = mapped_column(DateTime)
    arquivos: Mapped[list] = mapped_column(JSON)  # [{arquivo, linhas_lidas, linhas_gravadas}]
    ajustes: Mapped[list] = mapped_column(JSON)   # [{tipo, quantidade, explicacao}]
