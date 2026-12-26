"""Fila dos cálculos pesados: um por vez, entre todos os visitantes, para a memória não somar.

Vale para um processo só (app.producao sobe um). A ordem é SEMPRE: primeiro a vez na fila, depois as
travas do banco. Quem espera a vez não tem conexão nem trava aberta, então não há espera cruzada."""
import asyncio
import threading
from collections import deque
from concurrent.futures import Future
from contextlib import contextmanager
from contextvars import ContextVar

from fastapi import Depends, Request

from app.dependencias import COOKIE
from app.servicos.excecoes import EnvioEmAndamento


class Fila:
    """Vagas entregues por ordem de chegada, a threads e a código assíncrono."""

    def __init__(self, vagas: int):
        self.vagas, self.em_uso = vagas, 0
        self._trava = threading.Lock()
        self._espera: deque[Future] = deque()

    def entrar(self) -> Future:
        """O Future termina quando a vaga é sua. Depois, `sair()` uma vez."""
        vez = Future()
        with self._trava:
            if self.em_uso < self.vagas:
                self.em_uso += 1
                vez.set_result(None)
            else:
                self._espera.append(vez)
        return vez

    def sair(self) -> None:
        with self._trava:
            while self._espera:
                vez = self._espera.popleft()
                if vez.set_running_or_notify_cancel():  # False: quem pediu desistiu
                    vez.set_result(None)
                    return
            self.em_uso -= 1

    def desistir(self, vez: Future) -> None:
        if not vez.cancel():  # a vaga já tinha sido entregue
            self.sair()

    async def esperar(self) -> None:
        """Espera sem ocupar thread. Se o pedido for cancelado, a vaga não se perde."""
        vez = self.entrar()
        try:
            await asyncio.wrap_future(vez)
        except BaseException:
            self.desistir(vez)
            raise


CALCULO = Fila(1)
# Rodadas do agente ao mesmo tempo. Cada uma guarda os dados na memória enquanto espera a IA e, para
# calcular, espera a fila DENTRO de uma thread: o limite impede que essas esperas ocupem todas as threads.
RODADAS = Fila(2)

_com_a_vez: ContextVar[bool] = ContextVar("com_a_vez", default=False)


@contextmanager
def calculando():
    """Para um trecho de cálculo em código comum. Dentro de outro que já tem a vez, só segue."""
    if _com_a_vez.get():
        yield
        return
    CALCULO.entrar().result()
    marca = _com_a_vez.set(True)
    try:
        yield
    finally:
        _com_a_vez.reset(marca)
        CALCULO.sair()


async def _pedido_de_calculo():
    await CALCULO.esperar()
    marca = _com_a_vez.set(True)
    try:
        yield
    finally:
        _com_a_vez.reset(marca)
        CALCULO.sair()


# Cookies com um envio esperando a vez ou rodando. A marca do banco só nasce depois da fila: sem isto, um
# segundo envio do mesmo espaço (ou o "apagar") passaria enquanto o primeiro espera, em vez de receber 409.
_enviando: set[str] = set()


async def _envio_unico(request: Request):
    codigo = request.cookies.get(COOKIE)
    if codigo in _enviando:
        raise EnvioEmAndamento()
    if codigo:
        _enviando.add(codigo)
    try:
        yield
    finally:
        _enviando.discard(codigo)


async def _sem_envio_pendente(request: Request):
    if request.cookies.get(COOKIE) in _enviando:
        raise EnvioEmAndamento()


async def _pedido_de_rodada():
    await RODADAS.esperar()
    try:
        yield
    finally:
        RODADAS.sair()


# Vão em `dependencies=` da rota, que são resolvidas antes das outras (e do banco).
# scope="function": a vaga é devolvida antes de a resposta ser transmitida; cliente lento não segura a fila.
NA_FILA = Depends(_pedido_de_calculo, scope="function")
UMA_RODADA = Depends(_pedido_de_rodada, scope="function")
ENVIO_UNICO = Depends(_envio_unico, scope="function")  # vem antes de NA_FILA
SEM_ENVIO_PENDENTE = Depends(_sem_envio_pendente)
