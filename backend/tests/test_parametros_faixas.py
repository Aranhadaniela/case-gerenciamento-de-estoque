"""Faixas que o cálculo suporta: revisão até 3650 dias e campanhas entre 01/01/2000 e 31/12/2100.
Valem na ENTRADA. O que já está gravado continua abrindo, para poder ser corrigido."""
import time

import pytest
from sqlalchemy import text

from tests.auxiliares_api import criar_cliente, enviar_exemplo, parametros_de_exemplo


def campanha(inicio: str, fim: str) -> dict:
    return {"nome": "Campanha de teste", "inicio": inicio, "fim": fim}


@pytest.fixture
def cliente(motor_teste):
    return criar_cliente(motor_teste)


@pytest.mark.parametrize("troca", [
    {"periodo_revisao_dias": 3650},
    {"limite_cobertura_dias": 3650},
    {"campanhas": [campanha("2026-01-01", "2026-01-02")] * 50},
    {"campanhas": [campanha("2026-01-01", "2026-01-02") | {"nome": "x" * 200}]},
    {"campanhas": [campanha("2000-01-01", "2000-01-02")]},
    {"campanhas": [campanha("2100-12-30", "2100-12-31")]},
    {"campanhas": [campanha("2000-01-01", "2100-12-31")]},
])
def test_o_valor_exato_do_limite_e_aceito(cliente, troca):
    r = cliente.put("/api/parametros", json=parametros_de_exemplo(**troca))
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("troca,campo", [
    ({"periodo_revisao_dias": 3651}, "periodo_revisao_dias"),
    ({"limite_cobertura_dias": 3651}, "limite_cobertura_dias"),
    ({"campanhas": [campanha("2026-01-01", "2026-01-02")] * 51}, "campanhas"),
    ({"campanhas": [campanha("2026-01-01", "2026-01-02") | {"nome": "x" * 201}]}, "campanhas.0.nome"),
    ({"campanhas": [campanha("1999-12-31", "2000-01-02")]}, "campanhas.0.inicio"),
    ({"campanhas": [campanha("2100-12-30", "2101-01-01")]}, "campanhas.0.fim"),
])
def test_o_primeiro_valor_fora_do_limite_da_422_sem_gravar(cliente, troca, campo):
    r = cliente.put("/api/parametros", json=parametros_de_exemplo(**troca))
    assert r.status_code == 422, r.text
    assert [d["campo"] for d in r.json()["detalhes"]] == [campo]
    assert cliente.get("/api/parametros").json()["definidos"] is False


MAXIMOS = dict(
    orcamento_90_dias=9999999999.9999, custo_capital_ano=1, custo_armazenagem_mes=1, desconto_maximo=1,
    nivel_servico={"A": 0.999, "B": 0.999, "C": 0.999}, limite_cobertura_dias=3650,
    periodo_revisao_dias=3650, campanhas=[campanha("2000-01-01", "2100-12-31")])


@pytest.mark.parametrize("troca", [
    MAXIMOS,
    MAXIMOS | {"campanhas": []},  # a campanha longa esconde a demanda: sem ela há compras para simular
    MAXIMOS | {"campanhas": [campanha("2100-12-30", "2100-12-31") | {"nome": f"{i:0200d}"} for i in range(50)]},
], ids=["com_campanha_longa", "sem_campanha", "com_50_campanhas"])
def test_com_os_maximos_as_telas_de_calculo_respondem(cliente, troca):
    enviar_exemplo(cliente)
    assert cliente.put("/api/parametros", json=parametros_de_exemplo(**troca)).status_code == 200
    for rota in ("/api/visao-geral", "/api/compras-sugeridas", "/api/simulador"):
        inicio = time.monotonic()
        r = cliente.get(rota)
        assert r.status_code == 200, f"{rota}: {r.status_code}"
        assert time.monotonic() - inicio < 20, rota


def test_o_gravado_fora_dos_limites_ainda_abre_e_pode_ser_corrigido(cliente, motor_teste):
    """Como se tivesse sido gravado antes de os limites existirem."""
    enviar_exemplo(cliente)
    with motor_teste.begin() as c:
        c.execute(text("update parametros set orcamento_90_dias = 0, periodo_revisao_dias = 2147483647"))
        c.execute(text("update campanhas set inicio = '0001-01-01', fim = '9999-12-31'"))

    r = cliente.get("/api/parametros")
    assert r.status_code == 200, r.text
    lido = r.json()
    assert (lido["orcamento_90_dias"], lido["periodo_revisao_dias"]) == (0, 2147483647)
    assert (lido["campanhas"][0]["inicio"], lido["campanhas"][0]["fim"]) == ("0001-01-01", "9999-12-31")
    situacao = cliente.get("/api/situacao")
    assert situacao.status_code == 200 and situacao.json()["tem_parametros"] is True

    assert cliente.put("/api/parametros", json=parametros_de_exemplo()).status_code == 200
    assert cliente.get("/api/visao-geral").status_code == 200


ANALISES = ("/api/visao-geral", "/api/compras-sugeridas", "/api/compras-sugeridas/planilha", "/api/simulador",
            "/api/estoque-parado", "/api/rupturas")


@pytest.mark.parametrize("comando,recusa", [
    ("update parametros set periodo_revisao_dias = 3651", True),
    ("update parametros set periodo_revisao_dias = 2147483647", True),
    ("update campanhas set inicio = '0001-01-01', fim = '0001-02-01'", True),
    ("update campanhas set fim = '9999-12-31'", True),
    ("update parametros set limite_cobertura_dias = 2147483647", False),
    ("update parametros set orcamento_90_dias = 0", False),
])
def test_valor_antigo_nunca_da_500_nas_analises(cliente, motor_teste, comando, recusa):
    enviar_exemplo(cliente)
    assert cliente.put("/api/parametros", json=parametros_de_exemplo()).status_code == 200
    sku = cliente.get("/api/skus").json()[0]["sku"]
    with motor_teste.begin() as c:
        c.execute(text(comando))
    for rota in (*ANALISES, f"/api/skus/{sku}"):
        r = cliente.get(rota)
        assert r.status_code == (409 if recusa else 200), f"{rota}: {r.status_code}"
        if recusa:
            assert r.json()["codigo"] == "parametros_fora_dos_limites", rota
    assert cliente.get("/api/parametros").status_code == 200
    assert cliente.get("/api/situacao").status_code == 200
