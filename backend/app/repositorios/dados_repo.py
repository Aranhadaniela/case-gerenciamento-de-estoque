"""Acesso ao banco para os dados de um conjunto. Esta camada NÃO faz commit:
quem decide quando confirmar a transação é o serviço."""
import pandas as pd
from sqlalchemy import Date, Numeric, delete, func, insert, select
from sqlalchemy.orm import Session

from app.modelos import (CompraModelo, EstoqueDiarioModelo, FornecedorModelo, SkuModelo,
                         UltimaCargaModelo, VendaModelo)

TAMANHO_LOTE = 5000

# Ordem de inserção respeita as chaves estrangeiras; a de exclusão é a inversa.
ORDEM = [("fornecedores", FornecedorModelo), ("skus", SkuModelo), ("vendas", VendaModelo),
         ("estoque", EstoqueDiarioModelo), ("compras", CompraModelo)]


def _para_registros(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> lista de dicionários com tipos do Python (date, int, None)."""
    df = df.copy()
    for coluna in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[coluna]):
            df[coluna] = df[coluna].dt.date
    df = df.astype(object).where(df.notna(), None)
    return df.to_dict("records")


def apagar_dados(sessao: Session, conjunto_id: int) -> None:
    """Apaga os dados e o registro da carga de um conjunto, em bloco (mais rápido que a cascata)."""
    for modelo in [UltimaCargaModelo, *(m for _, m in reversed(ORDEM))]:
        sessao.execute(delete(modelo).where(modelo.conjunto_id == conjunto_id))


def inserir_dados(sessao: Session, conjunto_id: int, tabelas: dict[str, pd.DataFrame]) -> dict[str, int]:
    """Grava em lotes (inserção do SQLAlchemy Core, sem montar objetos). Devolve as linhas por tabela."""
    gravadas = {}
    for nome, modelo in ORDEM:
        df = tabelas[nome]
        for inicio in range(0, len(df), TAMANHO_LOTE):
            registros = _para_registros(df.iloc[inicio:inicio + TAMANHO_LOTE])
            for registro in registros:
                registro["conjunto_id"] = conjunto_id
            sessao.execute(insert(modelo.__table__), registros)
        gravadas[nome] = len(df)
    return gravadas


def contar_skus(sessao: Session, conjunto_id: int) -> int:
    return sessao.scalar(select(func.count()).select_from(SkuModelo).where(SkuModelo.conjunto_id == conjunto_id))


def existe_sku(sessao: Session, conjunto_id: int, sku: str) -> bool:
    return sessao.scalar(select(SkuModelo.sku).where(SkuModelo.conjunto_id == conjunto_id,
                                                     SkuModelo.sku == sku)) is not None


def ler_tabelas(sessao: Session, conjunto_id: int) -> dict[str, pd.DataFrame]:
    """Lê as 5 tabelas do conjunto como DataFrames (valores em float, datas em datetime), sem a
    coluna conjunto_id: o cálculo não sabe que ela existe."""
    conexao = sessao.connection()
    tabelas = {}
    for nome, modelo in ORDEM:
        colunas = [c for c in modelo.__table__.columns if c.name != "conjunto_id"]
        # Sempre na mesma ordem: o banco não garante nenhuma, e somar em outra ordem muda a última casa.
        df = pd.read_sql_query(select(*colunas).where(modelo.conjunto_id == conjunto_id)
                               .order_by(*modelo.__table__.primary_key.columns), conexao)
        for coluna in colunas:
            if isinstance(coluna.type, Numeric):
                df[coluna.name] = df[coluna.name].astype("float64")
            elif isinstance(coluna.type, Date) or coluna.name == "data":
                df[coluna.name] = pd.to_datetime(df[coluna.name])
        tabelas[nome] = df
    return tabelas


def maior_data(sessao: Session, conjunto_id: int):
    """Data de referência (maior data entre vendas e estoque) sem carregar as tabelas. None se vazio."""
    datas = [sessao.scalar(select(func.max(m.data)).where(m.conjunto_id == conjunto_id))
             for m in (VendaModelo, EstoqueDiarioModelo)]
    datas = [d for d in datas if d is not None]
    return max(datas) if datas else None
