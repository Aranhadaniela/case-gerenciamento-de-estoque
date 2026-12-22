"""Fixtures. Testes de banco só rodam no banco *_teste, nunca no principal."""
import pytest
from sqlalchemy.engine import make_url

from app.banco import Base, criar_fabrica_sessoes, criar_motor
from app.config import obter_configuracoes
from scripts.gerar_exemplo import gerar


@pytest.fixture(scope="session", autouse=True)
def dados_de_exemplo():
    """Os CSVs não vêm no repositório: são gerados de novo a cada execução dos testes."""
    gerar()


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
    return criar_motor(cfg.database_url_teste)


@pytest.fixture
def sessao(motor_teste):
    """Sessão com tabelas recriadas do zero a cada teste."""
    from app import modelos  # noqa: F401

    Base.metadata.drop_all(motor_teste)
    Base.metadata.create_all(motor_teste)
    with criar_fabrica_sessoes(motor_teste)() as s:
        yield s
