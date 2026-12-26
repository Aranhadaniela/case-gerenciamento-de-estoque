from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao, obter_visitante
from app.esquemas.simulador import Simulador
from app.fila import NA_FILA
from app.rotas.comum import ERRO_409, ERRO_422
from app.servicos import simulador as servico
from app.servicos.espacos import Visitante

roteador = APIRouter(tags=["simulador"])


@roteador.get("/simulador", dependencies=[NA_FILA], summary="Comparar níveis de serviço", response_model=Simulador, responses={**ERRO_409, **ERRO_422})
def simulador(nivel: float | None = None, sessao: Session = Depends(obter_sessao),
              visitante: Visitante = Depends(obter_visitante)):
    """Compara níveis de serviço sem gravar nada. `nivel` opcional: fração entre 0,5 e 0,999 (ex.: 0,975)."""
    return servico.simular_para_api(sessao, visitante.escopo, nivel)
