"""Fixtures. Testes de banco só rodam no banco *_teste, nunca no principal."""
import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.banco import criar_fabrica_sessoes, criar_motor
from app.config import obter_configuracoes
from app.repositorios import espaco_repo
from app.servicos.entradas import Escopo
from app.servicos.espacos import agora
from scripts.gerar_exemplo import gerar
from tests.banco_de_teste import limpar_banco


@pytest.fixture(scope="session", autouse=True)
def dados_de_exemplo():
    """Os CSVs não vêm no repositório: são gerados de novo a cada execução dos testes."""
    gerar()


@pytest.fixture(scope="session", autouse=True)
def sem_rede():
    """Nenhum teste sai da máquina, mesmo com uma chave de IA no .env. O modelo falso usa
    httpx.MockTransport e o TestClient tem transporte próprio; só a rede real é bloqueada."""
    def bloquear(self, pedido):
        raise AssertionError("Um teste tentou acessar a rede.")

    with pytest.MonkeyPatch.context() as m:
        m.setattr(httpx.HTTPTransport, "handle_request", bloquear)
        yield


@pytest.fixture(scope="session")
def motor_teste():
    cfg = obter_configuracoes()
    if not cfg.database_url_teste:
        pytest.skip("DATABASE_URL_TESTE não definida: testes de banco ignorados")
    # Travas de segurança: erro (não skip) para ninguém apagar o banco principal sem querer.
    if cfg.database_url_teste == cfg.database_url:
        pytest.exit("DATABASE_URL_TESTE igual a DATABASE_URL: abortando.", returncode=2)
    nome = make_url(cfg.database_url_teste).database or ""
    if not nome.endswith("_teste"):
        pytest.exit("O nome do banco de testes deve terminar em _teste: abortando.", returncode=2)
    if cfg.database_url and make_url(cfg.database_url).database == nome:
        pytest.exit("Banco de testes é o mesmo do principal: abortando.", returncode=2)
    motor = criar_motor(cfg.database_url_teste)
    # Uma execução por vez: duas no mesmo banco apagam as tabelas uma da outra.
    # Motor à parte: a conexão da trava não conta no pool que os testes observam.
    with criar_motor(cfg.database_url_teste).connect() as dona:
        dona.execute(text("SELECT pg_advisory_lock(730999)"))
        dona.commit()
        try:
            yield motor
        finally:
            dona.execute(text("SELECT pg_advisory_unlock(730999)"))
            dona.commit()


@pytest.fixture
def sessao(motor_teste):
    """Sessão com as tabelas vazias a cada teste."""
    limpar_banco(motor_teste)
    with criar_fabrica_sessoes(motor_teste)() as s:
        yield s


@pytest.fixture
def escopo(sessao):
    """Um conjunto vazio e um espaço, para testar serviços e repositórios sem passar pela API."""
    conjunto = espaco_repo.criar_conjunto(sessao, agora())
    espaco = espaco_repo.criar_espaco(sessao, "0" * 64, conjunto.id, agora())
    sessao.commit()
    return Escopo(conjunto.id, espaco)
