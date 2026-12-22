"""Acesso ao banco para os dados do negócio. Esta camada NÃO faz commit:
quem decide quando confirmar a transação é o serviço."""
import pandas as pd
from sqlalchemy import Date, Numeric, delete, func, insert, select
from sqlalchemy.orm import Session

from app.modelos import (CompraModelo, EstoqueDiarioModelo, FornecedorModelo,
                         ParametrosModelo, SkuModelo, VendaModelo)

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


def substituir_dados(sessao: Session, tabelas: dict[str, pd.DataFrame]) -> dict[str, int]:
    """Apaga os dados antigos e grava os novos em lotes. Não toca em parâmetros,
    campanhas nem ações. Devolve quantas linhas foram gravadas por tabela."""
    for _, modelo in reversed(ORDEM):
        sessao.execute(delete(modelo))

    gravadas = {}
    for nome, modelo in ORDEM:
        registros = _para_registros(tabelas[nome])
        for inicio in range(0, len(registros), TAMANHO_LOTE):
            sessao.execute(insert(modelo), registros[inicio:inicio + TAMANHO_LOTE])
        gravadas[nome] = len(registros)
    return gravadas


def contar_linhas(sessao: Session) -> dict[str, int]:
    """Quantas linhas há em cada tabela de dados (usado para pedir confirmação)."""
    contagem = {nome: sessao.scalar(select(func.count()).select_from(modelo))
                for nome, modelo in ORDEM}
    contagem["parametros"] = sessao.scalar(select(func.count()).select_from(ParametrosModelo))
    return contagem


def ler_tabelas(sessao: Session) -> dict[str, pd.DataFrame]:
    """Lê as 5 tabelas de dados como DataFrames (valores em float, datas em datetime)."""
    conexao = sessao.connection()
    tabelas = {}
    for nome, modelo in ORDEM:
        df = pd.read_sql_query(select(modelo), conexao)
        for coluna in modelo.__table__.columns:
            if isinstance(coluna.type, Numeric):
                df[coluna.name] = df[coluna.name].astype("float64")
            elif isinstance(coluna.type, Date) or coluna.name == "data":
                df[coluna.name] = pd.to_datetime(df[coluna.name])
        tabelas[nome] = df
    return tabelas


def maior_data(sessao: Session):
    """Data de referência (maior data entre vendas e estoque) sem carregar as tabelas. None se vazio."""
    datas = [sessao.scalar(select(func.max(m.data))) for m in (VendaModelo, EstoqueDiarioModelo)]
    datas = [d for d in datas if d is not None]
    return max(datas) if datas else None
