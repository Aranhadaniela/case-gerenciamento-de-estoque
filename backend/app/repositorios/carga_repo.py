"""Registro da última carga. Não faz commit (quem chama decide)."""
from datetime import datetime

from sqlalchemy.orm import Session

from app.modelos import UltimaCargaModelo


def gravar_ultima_carga(sessao: Session, arquivos: list[dict], ajustes: list[dict]) -> None:
    sessao.merge(UltimaCargaModelo(id=1, carregada_em=datetime.now().replace(microsecond=0),
                                   arquivos=arquivos, ajustes=ajustes))


def obter_ultima_carga(sessao: Session) -> UltimaCargaModelo | None:
    return sessao.get(UltimaCargaModelo, 1)
