from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agente.cliente import ClienteIA
from app.dependencias import obter_sessao, obter_visitante
from app.esquemas.situacao import Situacao
from app.rotas.agente import obter_cliente_ia
from app.servicos import situacao as servico
from app.servicos.espacos import Visitante

roteador = APIRouter(tags=["situação"])


@roteador.get("/situacao", summary="Situação do sistema", response_model=Situacao)
def situacao(sessao: Session = Depends(obter_sessao),
             visitante: Visitante = Depends(obter_visitante), cliente: ClienteIA = Depends(obter_cliente_ia)):
    """O que este visitante vê: dados, parâmetros e o espaço dele. Sempre responde 200."""
    return servico.obter(sessao, visitante, cliente.configurado)
