"""Dependências das rotas. A sessão do banco vem daqui; os testes trocam esta função
(`app.dependency_overrides`) por uma que usa o banco estoque_teste."""
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy.orm import Session, sessionmaker

from app.banco import criar_fabrica_sessoes, criar_motor
from app.config import obter_configuracoes


@lru_cache(maxsize=1)
def fabrica_de_sessoes() -> sessionmaker[Session]:
    return criar_fabrica_sessoes(criar_motor(obter_configuracoes().database_url))


def obter_sessao() -> Iterator[Session]:
    with fabrica_de_sessoes()() as sessao:
        yield sessao

