from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao, obter_visitante
from app.esquemas.visao_geral import VisaoGeral
from app.rotas.comum import ERRO_409
from app.servicos import visao_geral as servico
from app.servicos.espacos import Visitante

roteador = APIRouter(tags=["visão geral"])


@roteador.get("/visao-geral", summary="Visão geral", response_model=VisaoGeral, responses=ERRO_409)
def visao_geral(sessao: Session = Depends(obter_sessao),
                visitante: Visitante = Depends(obter_visitante)):
    """Capital em estoque (sem sobreposição), estoque parado, rupturas, compras do grupo 'agora' e SKUs no
    ponto de pedido. Tudo recalculado na hora."""
    return servico.calcular(sessao, visitante.escopo)
