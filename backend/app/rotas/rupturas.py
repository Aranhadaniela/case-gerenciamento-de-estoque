from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao, obter_visitante
from app.esquemas.rupturas import Rupturas
from app.fila import NA_FILA
from app.rotas.comum import ERRO_409, ERRO_422, Classe
from app.servicos import listagens
from app.servicos.espacos import Visitante

roteador = APIRouter(tags=["rupturas"])


@roteador.get("/rupturas", dependencies=[NA_FILA], summary="Venda perdida por ruptura", response_model=Rupturas, responses={**ERRO_409, **ERRO_422})
def rupturas(periodo: Literal["90d", "historico"] = "90d", fornecedor: str | None = None,
             categoria: str | None = None, classe: Classe | None = None, sessao: Session = Depends(obter_sessao),
             visitante: Visitante = Depends(obter_visitante)):
    """Venda perdida por ruptura (ESTIMATIVA), da maior para a menor receita perdida."""
    return listagens.rupturas(sessao, visitante.escopo, periodo, fornecedor=fornecedor, categoria=categoria, classe=classe)
