"""Entrada do container: `python -m app.producao`. Escuta em 0.0.0.0, na porta da variável PORT.
Em desenvolvimento, use `python -m app.servidor`, que só aceita 127.0.0.1.

Nenhuma mensagem daqui mostra o VALOR de uma variável: só o nome."""
import logging
import os
import sys
import time
from collections.abc import Mapping
from urllib.parse import urlsplit

import uvicorn
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import ArgumentError, OperationalError

from app.banco import criar_motor, normalizar_url
from app.config import Configuracoes

ENDERECO = "0.0.0.0"
OBRIGATORIAS = ("DATABASE_URL", "FRONTEND_URL")
TENTATIVAS_DE_BANCO, ESPERA_S = 30, 2

log = logging.getLogger("estoque.producao")


class ConfiguracaoInvalida(Exception):
    pass


def conferir(ambiente: Mapping[str, str]) -> tuple[Configuracoes, int]:
    """Devolve (configurações, porta) ou levanta ConfiguracaoInvalida com todos os problemas."""
    faltam = [nome for nome in OBRIGATORIAS if not ambiente.get(nome, "").strip()]
    if faltam:
        raise ConfiguracaoInvalida("Faltam variáveis obrigatórias: " + ", ".join(faltam))
    try:
        cfg = Configuracoes(_env_file=None)
    except ValidationError as erro:
        nomes = sorted({str(e["loc"][0]).upper() for e in erro.errors()})
        # `from None`: o erro original traz os valores.
        raise ConfiguracaoInvalida("Variáveis com valor inválido: " + ", ".join(nomes)) from None

    problemas = []
    try:
        url: URL | None = normalizar_url(cfg.database_url)
    except (ArgumentError, ValueError):
        url = None
    if url is None or url.drivername != "postgresql+psycopg" or not url.database:
        problemas.append("DATABASE_URL precisa ser uma URL do PostgreSQL (postgresql://...).")
    if not _frontend_valido(cfg.frontend_url):
        problemas.append("FRONTEND_URL precisa ser o endereço público, sem caminho: https://... "
                         "(http só para localhost).")
    if not cfg.cookie_secure:
        problemas.append("COOKIE_SECURE precisa ser true no container.")
    porta = ambiente.get("PORT", "").strip() or "8000"
    if not (porta.isascii() and porta.isdigit() and 0 < int(porta) < 65536):
        problemas.append("PORT precisa ser um número de porta.")
    if problemas:
        raise ConfiguracaoInvalida(" ".join(problemas))
    return cfg, int(porta)


def _frontend_valido(endereco: str) -> bool:
    """No formato em que o navegador manda o Origin, senão todo envio receberia 403."""
    try:
        partes = urlsplit(endereco.rstrip("/"))
        porta = partes.port
    except ValueError:
        return False
    local = partes.hostname in ("localhost", "127.0.0.1")
    return (partes.scheme == "https" or (partes.scheme == "http" and local)) and bool(partes.hostname) \
        and not (partes.path or partes.query or partes.fragment or partes.username) \
        and partes.netloc == partes.netloc.lower() and porta != {"https": 443, "http": 80}[partes.scheme]


def esperar_banco(url: str, tentativas: int = TENTATIVAS_DE_BANCO, espera: float = ESPERA_S) -> None:
    """Na publicação, a rede interna ou o banco podem demorar um pouco a responder."""
    motor = criar_motor(url)
    try:
        for tentativa in range(1, tentativas + 1):
            try:
                with motor.connect() as conexao:
                    conexao.execute(text("SELECT 1"))
                return
            except OperationalError:  # a mensagem original traz o endereço e o usuário
                log.warning("Banco ainda não respondeu (tentativa %s de %s).", tentativa, tentativas)
                if tentativa < tentativas:
                    time.sleep(espera)
        raise ConfiguracaoInvalida("Não foi possível conectar ao banco. Confira DATABASE_URL e se o banco está no ar.")
    finally:
        motor.dispose()


def principal() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    Configuracoes.model_config["env_file"] = None  # no container, só o ambiente vale
    try:
        cfg, porta = conferir(os.environ)
        esperar_banco(cfg.database_url)
    except ConfiguracaoInvalida as erro:
        log.error("O app não vai iniciar. %s", erro)
        sys.exit(1)
    # Um processo só: a fila dos cálculos (app/fila.py) vale dentro dele.
    uvicorn.run("app.main:app", host=ENDERECO, port=porta, workers=1)


if __name__ == "__main__":
    principal()
