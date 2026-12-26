"""Serve o frontend já montado no mesmo endereço da API (usado no container)."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def servir_telas(app: FastAPI, pasta: Path) -> None:
    """Endereço sem rota recebe o index.html, para recarregar uma tela interna (/compras) funcionar.
    /api e /assets ficam de fora: lá, o que não existe continua 404 em JSON."""
    pagina = pasta / "index.html"
    if not pagina.is_file():
        raise RuntimeError("PASTA_TELAS não tem as telas montadas (falta o index.html).")
    app.mount("/assets", StaticFiles(directory=pasta / "assets"), name="assets")
    nao_encontrado = app.router.default

    async def padrao(scope, receive, send):
        caminho = scope["path"]
        reservado = caminho in ("/api", "/assets") or caminho.startswith(("/api/", "/assets/"))
        if scope["type"] == "http" and scope["method"] in ("GET", "HEAD") and not reservado:
            # no-cache: depois de uma publicação, o navegador pega a página nova.
            await FileResponse(pagina, headers={"Cache-Control": "no-cache"})(scope, receive, send)
        else:
            await nao_encontrado(scope, receive, send)

    app.router.default = padrao
