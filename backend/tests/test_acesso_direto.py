"""O app abre direto: nenhuma rota pede login. Só o estoque_teste e dados fictícios."""
import pytest

from app.rotas.agente import obter_cliente_ia
from tests.auxiliares_api import CONFIRMA, arquivos_de_exemplo, configurar, criar_cliente, parametros_de_exemplo
from tests.modelo_falso import ModeloFalso

ROTAS = [("GET", "/api/situacao"), ("GET", "/api/parametros"), ("GET", "/api/visao-geral"),
         ("GET", "/api/compras-sugeridas"), ("GET", "/api/compras-sugeridas/planilha"), ("GET", "/api/rupturas"),
         ("GET", "/api/estoque-parado"), ("GET", "/api/skus"), ("GET", "/api/skus/{sku}"), ("GET", "/api/simulador"),
         ("POST", "/api/dados"), ("GET", "/api/dados/exemplo"), ("POST", "/api/dados/exemplo"), ("PUT", "/api/parametros"),
         ("PUT", "/api/estoque-parado/{sku}"),
         ("POST", "/api/agente/rodadas"), ("GET", "/api/agente/rodadas/ultima"),
         ("PUT", "/api/agente/rascunhos/{rascunho_id}"), ("GET", "/api/agente/rascunhos/{rascunho_id}/mensagem"),
         ("DELETE", "/api/espaco"), ("GET", "/api/saude")]

# Para quem chega sem cookie. O que não está aqui precisa de dados: 409 (rascunho: 404).
SEM_DADOS = {("GET", "/api/saude"): 200, ("GET", "/api/situacao"): 200, ("GET", "/api/parametros"): 200, ("POST", "/api/dados"): 200,
             ("GET", "/api/dados/exemplo"): 200, ("POST", "/api/dados/exemplo"): 200,
             ("PUT", "/api/parametros"): 200, ("GET", "/api/agente/rodadas/ultima"): 200,
             ("PUT", "/api/agente/rascunhos/{rascunho_id}"): 404,
             ("GET", "/api/agente/rascunhos/{rascunho_id}/mensagem"): 404, ("DELETE", "/api/espaco"): 204}


def _preparar(motor):
    c = criar_cliente(motor)
    configurar(c, ia_permitir_dados_proprios=True, ia_rodadas_por_dia=1000)
    c.app.dependency_overrides[obter_cliente_ia] = lambda: ModeloFalso().cliente
    return c


@pytest.fixture(scope="module")
def cliente(motor_teste):
    return _preparar(motor_teste)


def _corpo(metodo, caminho):
    if caminho == "/api/dados":
        return {"files": arquivos_de_exemplo()}
    if caminho == "/api/agente/rodadas":
        return {"json": CONFIRMA}
    if metodo != "PUT":
        return {}
    if caminho == "/api/parametros":
        return {"json": parametros_de_exemplo()}
    return {"json": {"status": "aprovado" if "rascunhos" in caminho else "em_analise"}}


def _pedir(cliente, metodo, caminho, rascunho_id=1):
    return cliente.request(metodo, caminho.format(sku="SKU-001", rascunho_id=rascunho_id), **_corpo(metodo, caminho))


def test_a_lista_de_rotas_deste_teste_esta_completa(cliente):
    existentes = {(m.upper(), c) for c, ms in cliente.app.openapi()["paths"].items() for m in ms}
    assert existentes == set(ROTAS)


@pytest.mark.parametrize("metodo,caminho", ROTAS)
def test_rota_responde_sem_cookie_e_sem_dados(cliente, metodo, caminho):
    cliente.cookies.clear()
    r = _pedir(cliente, metodo, caminho)
    assert r.status_code == SEM_DADOS.get((metodo, caminho), 409), r.text
    if r.status_code == 409:
        assert r.json()["codigo"] == "dados_nao_carregados"
    # só parâmetros, envio e demonstração criam espaço
    if (metodo, caminho) in (("POST", "/api/dados"), ("POST", "/api/dados/exemplo"), ("PUT", "/api/parametros")):
        assert "espaco=" in r.headers["set-cookie"]
    elif metodo != "DELETE":
        assert "set-cookie" not in r.headers


@pytest.fixture(scope="module")
def com_dados(motor_teste):
    """Um visitante com dados, parâmetros e uma rodada do agente."""
    c = _preparar(motor_teste)
    for metodo, caminho in (("POST", "/api/dados"), ("PUT", "/api/parametros"), ("POST", "/api/agente/rodadas")):
        assert _pedir(c, metodo, caminho).status_code == 200
    return c


@pytest.mark.parametrize("metodo,caminho", ROTAS)
def test_rota_responde_so_com_o_cookie_do_espaco(com_dados, metodo, caminho):
    rodada = com_dados.get("/api/agente/rodadas/ultima").json()  # None depois do DELETE, o último da lista
    r = _pedir(com_dados, metodo, caminho, rodada["rascunhos"][0]["id"] if rodada else 1)
    # a demonstração é recusada para quem já tem dados
    esperado = 409 if (metodo, caminho) == ("POST", "/api/dados/exemplo") else 204 if metodo == "DELETE" else 200
    assert r.status_code == esperado, r.text


@pytest.mark.parametrize("metodo,caminho", [("POST", "/api/entrar"), ("POST", "/api/sair"), ("GET", "/api/eu")])
def test_rotas_de_login_nao_existem(cliente, metodo, caminho):
    r = cliente.request(metodo, caminho)
    assert r.status_code == 404 and r.json()["codigo"] == "nao_encontrado"
