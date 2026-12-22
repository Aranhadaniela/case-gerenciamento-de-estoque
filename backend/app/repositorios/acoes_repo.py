"""Ações registradas sobre estoque parado, por espaço. Não faz commit."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modelos import AcaoEstoqueParadoModelo


def salvar_acao(sessao: Session, espaco_id: int, sku: str, status: str, observacao: str = "") -> None:
    sessao.merge(AcaoEstoqueParadoModelo(espaco_id=espaco_id, sku=sku, status=status, observacao=observacao))


def listar_acoes(sessao: Session, espaco_id: int) -> dict[str, AcaoEstoqueParadoModelo]:
    return {a.sku: a for a in sessao.scalars(
        select(AcaoEstoqueParadoModelo).where(AcaoEstoqueParadoModelo.espaco_id == espaco_id))}
