"""O app abre direto: toda rota de negócio responde sem cookie. Só o estoque_teste e dados fictícios."""
import pytest

from tests.auxiliares_api import arquivos_de_exemplo, criar_cliente, enviar_exemplo

ROTAS = [("GET", "/api/situacao"), ("GET", "/api/parametros"), ("GET", "/api/visao-geral"),
         ("GET", "/api/compras-sugeridas"), ("GET", "/api/compras-sugeridas/planilha"), ("GET", "/api/rupturas"),
         ("GET", "/api/estoque-parado"), ("GET", "/api/skus"), ("GET", "/api/skus/{sku}"), ("GET", "/api/simulador"),
         ("POST", "/api/dados"), ("PUT", "/api/parametros"), ("PUT", "/api/estoque-parado/{sku}")]


@pytest.fixture(scope="module")
def cliente(motor_teste):
    c = criar_cliente(motor_teste)
    enviar_exemplo(c)
    return c


def test_a_lista_de_rotas_deste_teste_esta_completa(cliente):
    existentes = {(m.upper(), c) for c, ms in cliente.app.openapi()["paths"].items() for m in ms}
    assert existentes == set(ROTAS)


@pytest.mark.parametrize("metodo,caminho", ROTAS)
def test_rota_de_negocio_responde_sem_cookie(cliente, metodo, caminho):
    cliente.cookies.clear()
    corpo = {}
    if caminho == "/api/dados":
        corpo = {"files": arquivos_de_exemplo()}
    elif metodo == "PUT" and caminho == "/api/parametros":
        atuais = cliente.get(caminho).json()
        corpo = {"json": {k: v for k, v in atuais.items() if k != "definidos"}}
    elif metodo == "PUT":
        corpo = {"json": {"status": "em_analise"}}
    r = cliente.request(metodo, caminho.replace("{sku}", "SKU-001"), **corpo)
    assert r.status_code == 200, r.text
    assert "set-cookie" not in r.headers


@pytest.mark.parametrize("metodo,caminho", [("POST", "/api/entrar"), ("POST", "/api/sair"), ("GET", "/api/eu")])
def test_rotas_de_login_nao_existem(cliente, metodo, caminho):
    r = cliente.request(metodo, caminho)
    assert r.status_code == 404 and r.json()["codigo"] == "nao_encontrado"
