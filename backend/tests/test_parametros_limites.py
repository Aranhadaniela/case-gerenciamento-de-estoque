"""Valores que não cabem nas colunas do banco (ou têm mais casas do que elas guardam) são recusados
com 422 no campo certo, sem gravar nada. Colunas: Numeric(14,4) no dinheiro, Numeric(6,4) nos
percentuais e Integer (32 bits) nos dias."""
import json

import pytest

from app.esquemas.parametros import Parametros
from tests.auxiliares_api import criar_cliente, enviar_exemplo, parametros_de_exemplo

NAO_CABE = [
    ("orcamento_90_dias", 0.00001),      # era gravado como zero, e toda leitura depois dava 500
    ("orcamento_90_dias", 1.23456),
    ("orcamento_90_dias", 1e10),         # estourava a coluna: 500
    ("orcamento_90_dias", 1e300),
    ("custo_capital_ano", 0.12345),
    ("custo_armazenagem_mes", 0.00001),
    ("desconto_maximo", 0.30001),
    ("nivel_servico.A", 0.98001),
    ("nivel_servico.B", 0.95005),
    ("nivel_servico.C", 0.90009),
    ("limite_cobertura_dias", 2**31),    # estourava a coluna: 500
    ("periodo_revisao_dias", 2**31),
]


def com(campo: str, valor) -> dict:
    corpo = parametros_de_exemplo()
    destino, nome = (corpo[campo.split(".")[0]], campo.split(".")[1]) if "." in campo else (corpo, campo)
    destino[nome] = valor
    return corpo


@pytest.fixture
def cliente(motor_teste):
    return criar_cliente(motor_teste)


@pytest.mark.parametrize("campo,valor", NAO_CABE)
def test_o_que_nao_cabe_na_coluna_da_422_no_campo_sem_gravar(cliente, campo, valor):
    r = cliente.put("/api/parametros", json=com(campo, valor))
    assert r.status_code == 422, r.text
    assert [d["campo"] for d in r.json()["detalhes"]] == [campo]
    lido = cliente.get("/api/parametros")
    assert lido.status_code == 200 and lido.json()["definidos"] is False


def test_recusa_nao_mexe_no_que_ja_estava_gravado(cliente):
    enviar_exemplo(cliente)
    antes = cliente.get("/api/parametros").json()
    assert cliente.put("/api/parametros", json=com("orcamento_90_dias", 0.00001)).status_code == 422
    assert cliente.get("/api/parametros").json() == antes
    assert cliente.get("/api/visao-geral").status_code == 200


@pytest.mark.parametrize("numero", ["1e999", "Infinity", "NaN"])
def test_numero_infinito_ou_invalido_da_422(cliente, numero):
    corpo = json.dumps(parametros_de_exemplo(orcamento_90_dias="NUMERO")).replace('"NUMERO"', numero)
    r = cliente.put("/api/parametros", content=corpo, headers={"Content-Type": "application/json"})
    assert r.status_code == 422, r.text


@pytest.mark.parametrize("campo,valor,gravado", [
    ("nivel_servico.A", 99.9 / 100, 0.999),   # 0.9990000000000001: não pode passar do limite
    ("nivel_servico.B", 57 / 100, 0.57),
    ("custo_capital_ano", 7 / 100, 0.07),
    ("custo_capital_ano", 0.1 + 0.2, 0.3),    # 0.30000000000000004
    ("desconto_maximo", 0.0001, 0.0001),
    ("orcamento_90_dias", 0.0001, 0.0001),
    ("orcamento_90_dias", 9999999999.9999, 9999999999.9999),
    ("orcamento_90_dias", 1234567.1 + 0.2, 1234567.3),
])
def test_valores_validos_continuam_aceitos(cliente, campo, valor, gravado):
    r = cliente.put("/api/parametros", json=com(campo, valor))
    assert r.status_code == 200, r.text
    lido = cliente.get("/api/parametros").json()
    for parte in campo.split("."):
        lido = lido[parte]
    assert lido == gravado


def test_o_maior_numero_de_dias_cabe_na_coluna():
    Parametros.model_validate(com("limite_cobertura_dias", 2**31 - 1))


def test_o_simulador_continua_aceitando_nivel_com_mais_casas(cliente):
    """A regra das casas é do que se GRAVA; o nível do simulador não é gravado."""
    enviar_exemplo(cliente)
    r = cliente.get("/api/simulador", params={"nivel": 0.975125})
    assert r.status_code == 200, r.text
    assert any(c["niveis"]["A"] == 0.975125 for c in r.json()["cenarios"])
