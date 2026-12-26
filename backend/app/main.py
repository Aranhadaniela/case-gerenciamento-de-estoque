"""Aplicação FastAPI. Em desenvolvimento, `python -m app.servidor` (sempre em 127.0.0.1); no container,
`python -m app.producao`."""
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.banco import criar_tabelas
from app.config import obter_configuracoes
from app.dependencias import COOKIE, fabrica_de_sessoes
from app.documentacao import DESCRICAO, GRUPOS
from app.erros_api import ERRO_INTERNO, registrar_tratadores, resposta
from app.rotas import (agente, compras, dados, espaco, estoque_parado, parametros, rupturas, saude, simulador,
                       situacao, skus, visao_geral)
from app.telas import servir_telas

SEGUNDOS_NO_DIA = 24 * 3600


def _gravar_cookie(resposta_http, visitante) -> None:
    """A validade de verdade é a do servidor; o cookie dura mais para o app poder avisar que expirou."""
    cfg = visitante.cfg
    resposta_http.set_cookie(
        COOKIE, visitante.cookie, max_age=max(30 * SEGUNDOS_NO_DIA, cfg.espaco_horas * 3600 + 7 * SEGUNDOS_NO_DIA),
        path="/", secure=cfg.cookie_secure, httponly=True, samesite="lax")


@asynccontextmanager
async def _ciclo_de_vida(_: FastAPI):
    criar_tabelas(fabrica_de_sessoes().kw["bind"])  # só cria o que falta
    yield


def criar_app(frontend_url: str | None = None) -> FastAPI:
    app = FastAPI(title="Decisão de estoque", version="1.0", lifespan=_ciclo_de_vida,
                  description=DESCRICAO, openapi_tags=GRUPOS)
    # CORS: somente o endereço do frontend, sem credenciais.
    app.add_middleware(CORSMiddleware, allow_origins=[frontend_url or obter_configuracoes().frontend_url],
                       allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"], allow_headers=["Content-Type"],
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

    # Por fora de tudo: nenhuma resposta de /api pode ficar em cache (nem 403 ou 500), e o cookie de um
    # espaço já criado vai mesmo quando o pedido termina em erro.
    @app.middleware("http")
    async def _espaco_e_cache(request: Request, call_next):
        try:
            r = await call_next(request)
        except Exception:
            logging.getLogger("estoque.api").exception("Erro inesperado")  # o detalhe fica só no log
            r = resposta(500, "erro_interno", ERRO_INTERNO)
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["X-Frame-Options"] = "DENY"
        r.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path == "/api" or request.url.path.startswith("/api/"):
            r.headers["Cache-Control"] = "no-store"
        visitante = getattr(request.state, "visitante", None)
        if visitante is not None and visitante.apagar_cookie:
            r.delete_cookie(COOKIE, path="/", secure=visitante.cfg.cookie_secure, httponly=True, samesite="lax")
        elif visitante is not None and visitante.cookie:
            _gravar_cookie(r, visitante)
        return r

    api = APIRouter(prefix="/api")
    for modulo in (situacao, dados, parametros, visao_geral, compras, rupturas, estoque_parado, skus, simulador,
                   agente, espaco, saude):
        api.include_router(modulo.roteador)
    app.include_router(api)
    if cfg.pasta_telas:
        servir_telas(app, cfg.pasta_telas)
    return app


app = criar_app()
