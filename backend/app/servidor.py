"""Sobe a API. O endereço é SEMPRE 127.0.0.1 (não há login): só esta máquina acessa."""
import uvicorn

from app.config import obter_configuracoes

ENDERECO = "127.0.0.1"


def principal() -> None:
    porta = obter_configuracoes().api_port
    print(f"API em http://{ENDERECO}:{porta}/docs")
    uvicorn.run("app.main:app", host=ENDERECO, port=porta)


if __name__ == "__main__":
    principal()
