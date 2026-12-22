"""Dependências das rotas. A sessão do banco vem daqui; os testes trocam `obter_sessao`
(`app.dependency_overrides`) por uma que usa o banco estoque_teste."""
from collections.abc import Iterator
from functools import lru_cache

from fastapi import Depends, Request
from sqlalchemy.orm import Session, sessionmaker

from app.banco import criar_fabrica_sessoes, criar_motor
from app.config import Configuracoes, obter_configuracoes
from app.servicos.espacos import Visitante

COOKIE = "espaco"


@lru_cache(maxsize=1)
def fabrica_de_sessoes() -> sessionmaker[Session]:
    return criar_fabrica_sessoes(criar_motor(obter_configuracoes().database_url))


def obter_sessao() -> Iterator[Session]:
    with fabrica_de_sessoes()() as sessao:
        yield sessao


def obter_visitante(request: Request, sessao: Session = Depends(obter_sessao),
                    cfg: Configuracoes = Depends(obter_configuracoes)) -> Visitante:
    """A única identificação do espaço, usada por todas as rotas. Em GET, deixa a sessão numa foto
    única do banco (REPEATABLE READ): um envio no meio da consulta não mistura dados."""
    visitante = Visitante(cfg, request.cookies.get(COOKIE))
    request.state.visitante = visitante
    visitante.localizar(sessao)
    visitante.registrar_uso(sessao)
    sessao.commit()
    if request.method == "GET":
        sessao.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        visitante.localizar(sessao)
    return visitante
