from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao
from app.esquemas.parametros import Parametros
from app.esquemas.parametros_api import ParametrosResposta
from app.rotas.comum import ERRO_403, ERRO_422
from app.servicos import parametros_servico

roteador = APIRouter(tags=["parâmetros"])


@roteador.get("/parametros", summary="Ler parâmetros", response_model=ParametrosResposta)
def ler_parametros(sessao: Session = Depends(obter_sessao)):
    """Parâmetros atuais. Se nada foi gravado: definidos = false e os campos null."""
    return ParametrosResposta.de(parametros_servico.obter(sessao))


@roteador.put("/parametros", summary="Gravar parâmetros", response_model=ParametrosResposta, responses={**ERRO_403, **ERRO_422})
def gravar_parametros(parametros: Parametros, sessao: Session = Depends(obter_sessao)):
    """Troca os parâmetros e TODAS as campanhas numa transação só. Percentuais são frações (0,12 = 12%)."""
    parametros_servico.salvar(sessao, parametros)
    return ParametrosResposta.de(parametros_servico.obter(sessao))
