from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao, obter_visitante
from app.esquemas.parametros import Parametros
from app.esquemas.parametros_api import ParametrosResposta
from app.rotas.comum import ERRO_403, ERRO_422
from app.servicos import espacos, parametros_servico
from app.servicos.espacos import Visitante

roteador = APIRouter(tags=["parâmetros"])


@roteador.get("/parametros", summary="Ler parâmetros", response_model=ParametrosResposta)
def ler_parametros(sessao: Session = Depends(obter_sessao),
                   visitante: Visitante = Depends(obter_visitante)):
    """Parâmetros atuais. Se nada foi gravado: definidos = false e os campos null."""
    return ParametrosResposta.de(parametros_servico.obter(sessao, visitante.escopo.espaco_id))


@roteador.put("/parametros", summary="Gravar parâmetros", response_model=ParametrosResposta, responses={**ERRO_403, **ERRO_422})
def gravar_parametros(parametros: Parametros, sessao: Session = Depends(obter_sessao),
                      visitante: Visitante = Depends(obter_visitante)):
    """Troca os parâmetros e TODAS as campanhas numa transação só. Percentuais são frações (0,12 = 12%)."""
    if visitante.id is None:
        espacos.limpar_vencidos(sessao, visitante.cfg)
    # para_mudar: espera a rodada ou decisão que está conferindo os dados terminar de gravar
    escopo = visitante.materializar(sessao, para_mudar=True)
    parametros_servico.salvar(sessao, escopo.espaco_id, parametros, escopo.conjunto_id)
    visitante.confirmar()
    return ParametrosResposta.de(parametros_servico.obter(sessao, escopo.espaco_id))
