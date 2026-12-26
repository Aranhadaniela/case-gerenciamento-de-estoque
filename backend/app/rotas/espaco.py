from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao, obter_visitante
from app.esquemas.base import ErroApi
from app.fila import SEM_ENVIO_PENDENTE
from app.rotas.comum import ERRO_403
from app.servicos import espacos
from app.servicos.espacos import Visitante

roteador = APIRouter(tags=["espaço"])


@roteador.delete("/espaco", dependencies=[SEM_ENVIO_PENDENTE], summary="Apagar o meu espaço", status_code=204, responses={
    **ERRO_403, 409: {"model": ErroApi, "description": "envio_em_andamento ou rodada_em_andamento"}})
def apagar_espaco(sessao: Session = Depends(obter_sessao), visitante: Visitante = Depends(obter_visitante)):
    """Apaga os dados, parâmetros, decisões e rascunhos deste visitante e o cookie. Sem espaço, também
    responde com sucesso."""
    espacos.apagar_espaco(sessao, visitante)
