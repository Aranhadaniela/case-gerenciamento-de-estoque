"""capital_para_decidir da Visão geral é o mesmo número da tela Estoque parado."""
import pytest

from tests.auxiliares_api import criar_cliente, enviar_exemplo


@pytest.fixture
def cliente(motor_teste):
    c = criar_cliente(motor_teste)
    enviar_exemplo(c)
    return c


def visao(cliente) -> dict:
    return cliente.get("/api/visao-geral").json()["estoque_parado"]


def da_tela_estoque_parado(cliente) -> float:
    r = cliente.get("/api/estoque-parado", params={"decisao": "para_decidir"})
    return r.json()["totais_filtro"]["capital_dos_skus_parados"]


def itens_parados(cliente) -> list[dict]:
    return cliente.get("/api/estoque-parado").json()["itens"]


def decidir(cliente, sku: str, status: str) -> None:
    r = cliente.put(f"/api/estoque-parado/{sku}", json={"status": status, "observacao": ""})
    assert r.status_code == 200, r.text


def test_os_dois_valores_sao_iguais_e_uma_decisao_diminui_so_este(cliente):
    antes = visao(cliente)
    assert antes["capital_para_decidir"] == da_tela_estoque_parado(cliente) == antes["capital_parado"] > 0

    primeiro, segundo = itens_parados(cliente)[:2]
    decidir(cliente, primeiro["sku"], "decidido")
    decidir(cliente, segundo["sku"], "em_analise")  # em análise ainda está para decidir
    depois = visao(cliente)

    assert depois["capital_para_decidir"] == da_tela_estoque_parado(cliente)
    assert depois["capital_para_decidir"] == pytest.approx(antes["capital_parado"] - primeiro["capital"])
    mudaram = {"capital_para_decidir", "decididos", "para_decidir"}
    assert {k: v for k, v in depois.items() if k not in mudaram} == {k: v for k, v in antes.items() if k not in mudaram}


def test_com_tudo_decidido_da_zero(cliente):
    for item in itens_parados(cliente):
        decidir(cliente, item["sku"], "decidido")
    resumo = visao(cliente)
    assert resumo["para_decidir"] == 0
    assert resumo["capital_para_decidir"] == da_tela_estoque_parado(cliente) == 0
    assert resumo["capital_parado"] > 0
