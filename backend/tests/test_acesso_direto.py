"""O app abre direto: nenhuma rota pede login. Só o estoque_teste e dados fictícios."""
import pytest

from tests.auxiliares_api import arquivos_de_exemplo, criar_cliente, parametros_de_exemplo

ROTAS = [("GET", "/api/situacao"), ("GET", "/api/parametros"), ("GET", "/api/visao-geral"),
         ("GET", "/api/compras-sugeridas"), ("GET", "/api/compras-sugeridas/planilha"), ("GET", "/api/rupturas"),
         ("GET", "/api/estoque-parado"), ("GET", "/api/skus"), ("GET", "/api/skus/{sku}"), ("GET", "/api/simulador"),
         ("POST", "/api/dados"), ("PUT", "/api/parametros"), ("PUT", "/api/estoque-parado/{sku}"),
         ("DELETE", "/api/espaco")]

# Para quem chega sem cookie. O que não está aqui precisa de dados: 409 .
SEM_DADOS = {("GET", "/api/situacao"): 200, ("GET", "/api/parametros"): 200, ("POST", "/api/dados"): 200,
             ("PUT", "/api/parametros"): 200, ("DELETE", "/api/espaco"): 204}


@pytest.fixture(scope="module")
def cliente(motor_teste):
    return criar_cliente(motor_teste)


def _corpo(metodo, caminho):
    if caminho == "/api/dados":
        return {"files": arquivos_de_exemplo()}
    if metodo != "PUT":
        return {}
    if caminho == "/api/parametros":
        return {"json": parametros_de_exemplo()}
    return {"json": {"status": "em_analise"}}


def _pedir(cliente, metodo, caminho):
    return cliente.request(metodo, caminho.format(sku="SKU-001"), **_corpo(metodo, caminho))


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
    # só parâmetros e envio criam espaço
    if (metodo, caminho) in (("POST", "/api/dados"), ("PUT", "/api/parametros")):
        assert "espaco=" in r.headers["set-cookie"]
    elif metodo != "DELETE":
        assert "set-cookie" not in r.headers


@pytest.fixture(scope="module")
def com_dados(motor_teste):
    """Um visitante com dados e parâmetros."""
    c = criar_cliente(motor_teste)
    for metodo, caminho in (("POST", "/api/dados"), ("PUT", "/api/parametros")):
        assert _pedir(c, metodo, caminho).status_code == 200
    return c


@pytest.mark.parametrize("metodo,caminho", ROTAS)
def test_rota_responde_so_com_o_cookie_do_espaco(com_dados, metodo, caminho):
    r = _pedir(com_dados, metodo, caminho)  # o DELETE é o último da lista
    assert r.status_code == (204 if metodo == "DELETE" else 200), r.text


@pytest.mark.parametrize("metodo,caminho", [("POST", "/api/entrar"), ("POST", "/api/sair"), ("GET", "/api/eu")])
def test_rotas_de_login_nao_existem(cliente, metodo, caminho):
    r = cliente.request(metodo, caminho)
    assert r.status_code == 404 and r.json()["codigo"] == "nao_encontrado"
