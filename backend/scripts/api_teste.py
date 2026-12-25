"""Sobe a API SÓ para os testes de navegador, no banco de teste. Nunca mostra o endereço nem a senha.

Uso (dentro de backend/):  python -m scripts.api_teste

Do .env (ou do ambiente) só sai DATABASE_URL_TESTE. O resto são valores fixos de teste.
A IA fica desligada. A variável opcional IA_FALSA_URL liga uma IA falsa dos testes, só em http na própria máquina.

Se as tabelas do banco de teste estiverem no formato antigo, elas são APAGADAS e criadas de novo.
"""
import logging
import os
import sys

import httpx
from sqlalchemy import make_url, text

from app.config import PASTA_BACKEND, Configuracoes

PORTA = 8001
VALORES_DE_TESTE = {
    "FRONTEND_URL": "http://localhost:5174", "API_PORT": str(PORTA), "COOKIE_SECURE": "false",
    "IA_CHAVE": "", "IA_MODELO": "", "IA_PERMITIR_DADOS_PROPRIOS": "false", "MAX_UPLOAD_MB": "25",
    "ESPACO_HORAS": "24",
    "LIMITE_ESPACOS_COM_DADOS": "100",  # sobras de testes interrompidos não lotam o app
}


def valores_da_ia_falsa(endereco: str) -> dict:
    """Sem endereço, nada muda. Com ele, só http em 127.0.0.1 ou localhost: nenhum teste chama uma IA de verdade."""
    if not endereco:
        return {}
    try:
        url = httpx.URL(endereco)  # o mesmo leitor de endereços que o cliente da IA usa
    except httpx.InvalidURL:
        url = None
    if url is None or url.scheme != "http" or url.host not in ("127.0.0.1", "localhost") or url.userinfo:
        sys.exit("IA_FALSA_URL só pode ser um endereço http em 127.0.0.1 ou localhost. Nada foi iniciado.")
    return {
        "IA_BASE_URL": endereco, "IA_MODELO": "modelo-falso", "IA_CHAVE": "chave-falsa",
        "IA_PERMITIR_DADOS_PROPRIOS": "true",
        "IA_RODADAS_POR_DIA": "100000",  # o uso de execuções antigas continua no banco de teste
        "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost",  # nunca passar por um proxy
    }


def ler_url_de_teste() -> str:
    """A variável de ambiente vale mais; sem ela, lê só a linha dela no backend/.env."""
    url = os.environ.get("DATABASE_URL_TESTE", "").strip()
    arquivo = PASTA_BACKEND / ".env"
    if not url and arquivo.is_file():
        with arquivo.open(encoding="utf-8") as linhas:
            for linha in linhas:
                chave, separador, valor = linha.partition("=")
                if separador and chave.strip() == "DATABASE_URL_TESTE":
                    url = valor.strip().strip("'\"")
    if not url:
        sys.exit("DATABASE_URL_TESTE não definida: informe no ambiente ou no backend/.env.")
    return url


def preparar_banco(url: str) -> None:
    from app.banco import criar_motor, criar_tabelas
    from scripts.recriar_banco import executar

    errado = "O nome do banco de testes deve terminar em _teste. Nada foi alterado."
    if not (make_url(url).database or "").endswith("_teste"):
        sys.exit(errado)
    motor = criar_motor(url)
    with motor.connect() as conexao:  # confere também o banco em que a conexão caiu de fato
        if not conexao.execute(text("select current_database()")).scalar_one().endswith("_teste"):
            sys.exit(errado)
    try:
        criar_tabelas(motor)
    except RuntimeError:  # formato antigo
        executar(motor, perguntar=lambda _: motor.url.database)
    motor.dispose()


def principal() -> None:
    try:
        url = ler_url_de_teste()
        # A API não pode ler o .env: tudo o que ela precisa vai pelo ambiente.
        Configuracoes.model_config["env_file"] = None
        ia_falsa = valores_da_ia_falsa(os.environ.get("IA_FALSA_URL", "").strip())
        os.environ.update(VALORES_DE_TESTE | ia_falsa, DATABASE_URL=url)
        preparar_banco(url)
    except Exception as erro:  # a mensagem original pode conter o endereço
        sys.exit(f"Não foi possível preparar o banco de teste ({type(erro).__name__}).")

    # No log, erros aparecem só pelo tipo.
    logging.Formatter.formatException = lambda self, info: info[0].__name__
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=PORTA)


if __name__ == "__main__":
    principal()
