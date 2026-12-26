"""Fila dos cálculos: um por vez, sempre devolvida, e livre enquanto se espera a IA."""
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from app import fila
from app.repositorios import dados_repo
from app.rotas.agente import obter_cliente_ia
from app.servicos import carga_dados, visao_geral
from tests.auxiliares_api import (CONFIRMA, arquivos_recortados, configurar, criar_cliente, enviar_exemplo,
                                  outro_visitante)
from tests.modelo_falso import ModeloFalso, agora_e_concluir

PRAZO = 30


@pytest.fixture
def cliente(motor_teste):
    c = criar_cliente(motor_teste)
    enviar_exemplo(c, arquivos_recortados())
    return c


@pytest.fixture(autouse=True)
def fila_livre_antes_e_depois():
    assert fila.CALCULO.em_uso == fila.RODADAS.em_uso == 0
    yield
    assert fila.CALCULO.em_uso == fila.RODADAS.em_uso == 0


def test_dois_pedidos_ao_mesmo_tempo_calculam_um_por_vez(cliente, motor_teste, monkeypatch):
    original = visao_geral.calcular
    entrou, liberar, dentro, maximo = threading.Event(), threading.Event(), [], []

    def devagar(*args):
        dentro.append(1)
        maximo.append(len(dentro))
        entrou.set()
        assert liberar.wait(PRAZO)
        try:
            return original(*args)
        finally:
            dentro.pop()

    monkeypatch.setattr(visao_geral, "calcular", devagar)
    with ThreadPoolExecutor(2) as threads:
        primeiro = threads.submit(cliente.get, "/api/visao-geral")
        assert entrou.wait(PRAZO)
        conexoes = motor_teste.pool.checkedout()
        segundo = threads.submit(cliente.get, "/api/visao-geral")
        assert not threading.Event().wait(0.5) and not segundo.done()
        assert motor_teste.pool.checkedout() == conexoes  # quem espera não abriu conexão nem trava
        assert cliente.get("/api/saude").status_code == 200  # fora da fila
        assert cliente.get("/api/situacao").status_code == 200
        liberar.set()
        assert primeiro.result(PRAZO).status_code == segundo.result(PRAZO).status_code == 200
    assert max(maximo) == 1


def test_envio_esperando_a_vez_ja_conta_como_em_andamento(cliente):
    saida = {}
    with fila.calculando(), ThreadPoolExecutor(1) as threads:
        primeiro = threads.submit(cliente.post, "/api/dados", files=arquivos_recortados())
        while not fila._enviando:
            assert not primeiro.done()
            threading.Event().wait(0.05)
        for r in (cliente.post("/api/dados", files=arquivos_recortados()), cliente.delete("/api/espaco")):
            saida[r.request.method] = (r.status_code, r.json()["codigo"])
        fila.CALCULO.sair()  # solta a fila para o primeiro terminar
        try:
            assert primeiro.result(PRAZO).status_code == 200
        finally:
            fila.CALCULO.entrar().result()
    assert saida == {"POST": (409, "envio_em_andamento"), "DELETE": (409, "envio_em_andamento")}
    assert not fila._enviando


def test_erro_no_meio_devolve_a_vez(cliente, monkeypatch):
    original = visao_geral.calcular

    def quebrar(*args):
        raise RuntimeError("falha de teste")

    monkeypatch.setattr(visao_geral, "calcular", quebrar)
    assert cliente.get("/api/visao-geral").status_code == 500
    monkeypatch.setattr(visao_geral, "calcular", original)
    assert cliente.get("/api/visao-geral").status_code == 200
    assert cliente.get("/api/skus/NAO-EXISTE").status_code == 404
    assert cliente.get("/api/compras-sugeridas?classe=Z").status_code == 422


def test_todo_carregamento_de_dados_acontece_com_a_vez(cliente, monkeypatch):
    """Inclui envio, telas, planilha, rodada, decisão e mensagem. Rota de cálculo nova sem a fila cai aqui."""
    ler, processar, vezes = dados_repo.ler_tabelas, carga_dados.processar_detalhado, []

    def conferir(funcao):
        def chamar(*args):
            assert fila.CALCULO.em_uso == 1
            vezes.append(1)
            return funcao(*args)
        return chamar

    monkeypatch.setattr(dados_repo, "ler_tabelas", conferir(ler))
    monkeypatch.setattr(carga_dados, "processar_detalhado", conferir(processar))
    configurar(cliente, ia_permitir_dados_proprios=True, ia_rodadas_por_dia=1000)
    assert cliente.post("/api/dados", files=arquivos_recortados()).status_code == 200
    rodada = cliente.post("/api/agente/rodadas", json=CONFIRMA)
    assert rodada.status_code == 200, rodada.text
    rascunho = rodada.json()["rascunhos"][0]["id"]
    for caminho in ("visao-geral", "compras-sugeridas", "compras-sugeridas/planilha", "rupturas", "estoque-parado",
                    "skus", "skus/SKU-001", "simulador", f"agente/rascunhos/{rascunho}/mensagem"):
        assert cliente.get(f"/api/{caminho}").status_code == 200, caminho
    assert cliente.put(f"/api/agente/rascunhos/{rascunho}", json={"status": "aprovado"}).status_code == 200
    assert len(vezes) > 12


def test_agente_esperando_a_ia_nao_segura_a_fila(cliente):
    chamou, responder = threading.Event(), threading.Event()

    def ia_lenta(corpo):
        chamou.set()
        assert responder.wait(PRAZO)
        return agora_e_concluir(corpo)

    modelo = ModeloFalso(ia_lenta)
    cliente.app.dependency_overrides[obter_cliente_ia] = lambda: modelo.cliente
    configurar(cliente, ia_permitir_dados_proprios=True, ia_rodadas_por_dia=1000)
    with ThreadPoolExecutor(1) as threads:
        rodada = threads.submit(cliente.post, "/api/agente/rodadas", json=CONFIRMA)
        assert chamou.wait(PRAZO)
        assert fila.CALCULO.em_uso == 0
        assert cliente.get("/api/visao-geral").status_code == 200
        outro = outro_visitante(cliente)
        assert outro.post("/api/dados", files=arquivos_recortados()).status_code == 200
        responder.set()
        r = rodada.result(PRAZO)
    assert r.status_code == 200, r.text


def test_calculo_dentro_de_calculo_nao_trava():
    with fila.calculando():
        with fila.calculando():
            assert fila.CALCULO.em_uso == 1
        assert fila.CALCULO.em_uso == 1


def test_quem_desiste_de_esperar_nao_prende_a_fila():
    async def roteiro():
        await fila.CALCULO.esperar()
        desiste = asyncio.create_task(fila.CALCULO.esperar())
        fica = asyncio.create_task(fila.CALCULO.esperar())
        await asyncio.sleep(0)
        desiste.cancel()
        with pytest.raises(asyncio.CancelledError):
            await desiste
        fila.CALCULO.sair()
        await asyncio.wait_for(fica, PRAZO)
        fila.CALCULO.sair()
        # cancelado depois de a vaga já ter sido entregue
        await fila.CALCULO.esperar()
        entregue = asyncio.create_task(fila.CALCULO.esperar())
        await asyncio.sleep(0)
        fila.CALCULO.sair()
        entregue.cancel()
        with pytest.raises(asyncio.CancelledError):
            await entregue

    asyncio.run(roteiro())
