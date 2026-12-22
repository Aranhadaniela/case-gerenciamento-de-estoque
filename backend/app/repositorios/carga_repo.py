"""Registro da carga de cada conjunto. Não faz commit (quem chama decide)."""
from datetime import datetime

from sqlalchemy.orm import Session

from app.modelos import UltimaCargaModelo


def gravar_ultima_carga(sessao: Session, conjunto_id: int, arquivos: list[dict], ajustes: list[dict]) -> None:
    sessao.merge(UltimaCargaModelo(conjunto_id=conjunto_id, carregada_em=datetime.now().replace(microsecond=0),
                                   arquivos=arquivos, ajustes=ajustes))


def obter_ultima_carga(sessao: Session, conjunto_id: int) -> UltimaCargaModelo | None:
    return sessao.get(UltimaCargaModelo, conjunto_id, populate_existing=True)
