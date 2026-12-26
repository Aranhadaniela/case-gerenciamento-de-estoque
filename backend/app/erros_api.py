"""Formato único de erro da API: {"codigo", "mensagem", "detalhes"}, com tratadores para cada situação."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as ErroHttp

from app.agente.erros import ErroDoAgente
from app.calculo.simulador import NivelDeServicoInvalido
from app.servicos.excecoes import (DadosJaCarregados, DadosNaoCarregados, EnvioEmAndamento, EspacoApagado, LimiteDeEspacos,
                                   ParametrosAusentes, ParametrosForaDosLimites, SkuNaoEncontrado)

log = logging.getLogger("estoque.api")


class ArquivosInvalidos(Exception):
    """A carga foi recusada: `arquivos` traz os 5 arquivos com situação e erros."""

    def __init__(self, arquivos: list[dict]):
        self.arquivos = arquivos
        super().__init__("Os arquivos enviados têm problemas.")


class ArquivoGrande(Exception):
    def __init__(self, arquivo: str, limite_mb: int):
        self.arquivo, self.limite_mb = arquivo, limite_mb
        super().__init__(f"O arquivo {arquivo} passa de {limite_mb} MB.")


def resposta(status: int, codigo: str, mensagem: str, detalhes=None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"codigo": codigo, "mensagem": mensagem, "detalhes": detalhes})


ERRO_INTERNO = "Erro interno. Tente de novo; se continuar, avise quem mantém o sistema."
CODIGOS_HTTP = {404: "nao_encontrado", 405: "metodo_nao_permitido", 413: "arquivo_grande_demais"}


def registrar_tratadores(app: FastAPI) -> None:
    @app.exception_handler(DadosNaoCarregados)
    async def _sem_dados(_: Request, e: DadosNaoCarregados):
        return resposta(409, "dados_nao_carregados", str(e))

    @app.exception_handler(DadosJaCarregados)
    async def _com_dados(_: Request, e: DadosJaCarregados):
        return resposta(409, "dados_ja_carregados", str(e))

    @app.exception_handler(ParametrosAusentes)
    async def _sem_parametros(_: Request, e: ParametrosAusentes):
        return resposta(409, "parametros_ausentes", str(e))

    @app.exception_handler(ParametrosForaDosLimites)
    async def _fora(_: Request, e: ParametrosForaDosLimites):
        return resposta(409, "parametros_fora_dos_limites", str(e))

    @app.exception_handler(LimiteDeEspacos)
    async def _cheio(_: Request, e: LimiteDeEspacos):
        return resposta(503, "limite_de_espacos", str(e))

    @app.exception_handler(EnvioEmAndamento)
    async def _envio(_: Request, e: EnvioEmAndamento):
        return resposta(409, "envio_em_andamento", str(e))

    @app.exception_handler(EspacoApagado)
    async def _apagado(_: Request, e: EspacoApagado):
        return resposta(409, "espaco_apagado", str(e))

    @app.exception_handler(SkuNaoEncontrado)
    async def _sku(_: Request, e: SkuNaoEncontrado):
        return resposta(404, "sku_nao_encontrado", str(e))

    @app.exception_handler(NivelDeServicoInvalido)
    async def _nivel(_: Request, e: NivelDeServicoInvalido):
        return resposta(422, "nivel_invalido", str(e))

    @app.exception_handler(ErroDoAgente)
    async def _agente(_: Request, e: ErroDoAgente):
        return resposta(e.status, e.codigo, str(e))

    @app.exception_handler(ArquivosInvalidos)
    async def _arquivos(_: Request, e: ArquivosInvalidos):
        return resposta(422, "arquivos_invalidos", str(e), e.arquivos)

    @app.exception_handler(ArquivoGrande)
    async def _grande(_: Request, e: ArquivoGrande):
        return resposta(413, "arquivo_grande_demais", str(e), {"arquivo": e.arquivo, "limite_mb": e.limite_mb})

    @app.exception_handler(RequestValidationError)
    async def _entrada(_: Request, e: RequestValidationError):
        # Só o campo e o motivo: nunca devolve o valor enviado.
        detalhes = [{"campo": ".".join(str(p) for p in erro["loc"] if p not in ("body", "query", "path")),
                     "motivo": erro["msg"]} for erro in e.errors()]
        return resposta(422, "entrada_invalida", "Algum dado enviado não é válido.", detalhes)

    @app.exception_handler(ErroHttp)
    async def _http(_: Request, e: ErroHttp):
        return resposta(e.status_code, CODIGOS_HTTP.get(e.status_code, "erro_http"), str(e.detail))

    @app.exception_handler(Exception)
    async def _inesperado(_: Request, e: Exception):
        log.exception("Erro inesperado")  # o detalhe fica só no log
        return resposta(500, "erro_interno", ERRO_INTERNO)
