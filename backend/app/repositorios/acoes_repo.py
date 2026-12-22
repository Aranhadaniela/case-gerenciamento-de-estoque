"""Ações registradas sobre estoque parado. Não faz commit."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modelos import AcaoEstoqueParadoModelo


def salvar_acao(sessao: Session, sku: str, status: str, observacao: str = "") -> None:
    sessao.merge(AcaoEstoqueParadoModelo(sku=sku, status=status, observacao=observacao))


def listar_acoes(sessao: Session) -> dict[str, AcaoEstoqueParadoModelo]:
    return {a.sku: a for a in sessao.scalars(select(AcaoEstoqueParadoModelo))}
