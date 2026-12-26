from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agente.cliente import ClienteIA
from app.config import Configuracoes, obter_configuracoes
from app.dependencias import obter_sessao, obter_visitante
from app.esquemas.agente import (DecisaoDoRascunho, MensagemDoPedido, PedidoDeRodada, Rascunho,
                                 RodadaDoAgente)
from app.esquemas.base import ErroApi
from app.fila import NA_FILA, UMA_RODADA
from app.rotas.comum import ERRO_403, ERRO_422
from app.servicos import agente
from app.servicos.espacos import Visitante

roteador = APIRouter(prefix="/agente", tags=["agente"])


def obter_cliente_ia(cfg: Configuracoes = Depends(obter_configuracoes)) -> ClienteIA:
    return ClienteIA.da_configuracao(cfg)


def _erro(descricao: str) -> dict:
    return {"model": ErroApi, "description": descricao}


ERRO_404_RASCUNHO = {404: _erro("rascunho_nao_encontrado")}
ERROS_DA_RODADA = {
    **ERRO_403,
    409: _erro("dados_nao_carregados, parametros_ausentes, parametros_fora_dos_limites, dados_proprios_bloqueados, "
               "confirmacao_necessaria, rodada_em_andamento ou dados_mudaram_durante_rodada"),
    429: _erro("limite_rodadas_espaco, limite_rodadas_total ou ia_limite_atingido (provedor)"),
    422: _erro("entrada_invalida"), 502: _erro("ia_indisponivel"), 503: _erro("ia_nao_configurada")}


@roteador.post("/rodadas", dependencies=[UMA_RODADA], summary="Rodar o agente", response_model=RodadaDoAgente, responses=ERROS_DA_RODADA)
def rodar(pedido: PedidoDeRodada | None = None, sessao: Session = Depends(obter_sessao),
          visitante: Visitante = Depends(obter_visitante), cliente: ClienteIA = Depends(obter_cliente_ia)):
    """Exige confirmo_envio_ia = true. Envia à IA códigos, classes, datas e números e grava os rascunhos para revisão. Uma rodada por vez.
    Uma rodada concluída substitui os rascunhos ainda não aprovados. Nada é enviado a fornecedores."""
    return agente.rodar(sessao, visitante, cliente, bool(pedido and pedido.confirmo_envio_ia))


@roteador.get("/rodadas/ultima", summary="Última rodada", response_model=RodadaDoAgente | None)
def ultima_rodada(sessao: Session = Depends(obter_sessao),
                  visitante: Visitante = Depends(obter_visitante)):
    """A última rodada, ou null se o agente nunca rodou."""
    return agente.ultima(sessao, visitante.escopo.espaco_id)


@roteador.put("/rascunhos/{rascunho_id}", dependencies=[NA_FILA], summary="Aprovar ou descartar um rascunho", response_model=Rascunho,
              responses={**ERRO_403, **ERRO_404_RASCUNHO, **ERRO_422, 409: _erro(
                  "rascunho_desatualizado, rascunho_indisponivel, compra_anterior_pendente, "
                  "compra_posterior_aprovada, rodada_em_andamento ou dados_nao_carregados")})
def decidir(rascunho_id: int, decisao: DecisaoDoRascunho, sessao: Session = Depends(obter_sessao),
            visitante: Visitante = Depends(obter_visitante)):
    return agente.decidir(sessao, visitante, rascunho_id, decisao.status)


@roteador.get("/rascunhos/{rascunho_id}/mensagem", dependencies=[NA_FILA], summary="Texto do pedido para copiar",
              response_model=MensagemDoPedido,
              responses={**ERRO_404_RASCUNHO, **ERRO_422,
                         409: _erro("rascunho_desatualizado ou rascunho_indisponivel")})
def mensagem(rascunho_id: int, sessao: Session = Depends(obter_sessao),
             visitante: Visitante = Depends(obter_visitante)):
    return agente.mensagem(sessao, visitante.escopo, rascunho_id)
