"""Aplicação FastAPI. Rode com `python -m app.servidor` (sempre em 127.0.0.1)."""
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.banco import criar_motor, criar_tabelas
from app.config import obter_configuracoes
from app.documentacao import DESCRICAO, GRUPOS
from app.erros_api import registrar_tratadores, resposta
from app.rotas import (compras, dados, estoque_parado, parametros, rupturas, simulador, situacao, skus,
                       visao_geral)


@asynccontextmanager
async def _ciclo_de_vida(_: FastAPI):
    criar_tabelas(criar_motor(obter_configuracoes().database_url))  # só cria o que falta
    yield


def criar_app(frontend_url: str | None = None) -> FastAPI:
    app = FastAPI(title="Decisão de estoque", version="1.0", lifespan=_ciclo_de_vida,
                  description=DESCRICAO, openapi_tags=GRUPOS)
    # CORS: somente o endereço do frontend, sem credenciais.
    app.add_middleware(CORSMiddleware, allow_origins=[frontend_url or obter_configuracoes().frontend_url],
                       allow_methods=["GET", "POST", "PUT", "OPTIONS"], allow_headers=["Content-Type"],
                       allow_credentials=False, expose_headers=["Content-Disposition"])
    registrar_tratadores(app)

    # Origin: em POST/PUT/DELETE, se o cabeçalho existir, tem de ser o frontend ou a própria API.
    cfg = obter_configuracoes()
    permitidas = {(frontend_url or cfg.frontend_url).rstrip("/"), f"http://127.0.0.1:{cfg.api_port}",
                  f"http://localhost:{cfg.api_port}"}

    @app.middleware("http")
    async def _checar_origem(request: Request, call_next):
        origem = request.headers.get("origin")
        if request.method in ("POST", "PUT", "DELETE") and origem is not None and origem.rstrip("/") not in permitidas:
            return resposta(403, "origem_nao_permitida", "Origem não permitida.")
        return await call_next(request)

    api = APIRouter(prefix="/api")
    for modulo in (situacao, dados, parametros, visao_geral, compras, rupturas, estoque_parado, skus, simulador):
        api.include_router(modulo.roteador)
    app.include_router(api)
    return app


app = criar_app()
