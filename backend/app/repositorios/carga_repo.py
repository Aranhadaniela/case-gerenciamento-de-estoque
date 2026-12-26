"""Registro da carga de cada conjunto. Não faz commit (quem chama decide).

As marcas abaixo vão dentro de cada item do JSON `arquivos`: não há coluna para elas."""
from datetime import datetime

from sqlalchemy.orm import Session

from app.modelos import UltimaCargaModelo

DEMONSTRACAO = "demonstracao"  # os dados são os fictícios
PARAMETROS_DE_EXEMPLO = "parametros_de_exemplo"  # dados próprios, mas os parâmetros ainda são os da demonstração


def gravar_ultima_carga(sessao: Session, conjunto_id: int, arquivos: list[dict], ajustes: list[dict]) -> None:
    sessao.merge(UltimaCargaModelo(conjunto_id=conjunto_id, carregada_em=datetime.now().replace(microsecond=0),
                                   arquivos=arquivos, ajustes=ajustes))


def obter_ultima_carga(sessao: Session, conjunto_id: int) -> UltimaCargaModelo | None:
    return sessao.get(UltimaCargaModelo, conjunto_id, populate_existing=True)


def tem_marca(carga: UltimaCargaModelo | None, marca: str) -> bool:
    return carga is not None and any(item.get(marca) for item in carga.arquivos)


def marcar(sessao: Session, conjunto_id: int, marca: str, ligada: bool = True) -> None:
    carga = obter_ultima_carga(sessao, conjunto_id)
    if carga is None or tem_marca(carga, marca) == ligada:
        return
    # lista nova: o SQLAlchemy não percebe mudança dentro do JSON
    carga.arquivos = [{**item, marca: True} if ligada else {k: v for k, v in item.items() if k != marca}
                      for item in carga.arquivos]
    sessao.flush()
