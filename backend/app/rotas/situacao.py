from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao
from app.esquemas.situacao import Situacao
from app.servicos import situacao as servico

roteador = APIRouter(tags=["situação"])


@roteador.get("/situacao", summary="Situação do sistema", response_model=Situacao)
def situacao(sessao: Session = Depends(obter_sessao)):
    """O que já foi carregado. Sempre responde 200."""
    return servico.obter(sessao)
