"""Checagem de Origin e erros 422 sem o valor enviado. Só o estoque_teste e dados fictícios."""
import json

import pytest

from scripts.gerar_exemplo import PASTA_PADRAO
from tests.auxiliares_api import FRONTEND, arquivos_de_exemplo, criar_cliente


@pytest.fixture
def cliente(motor_teste):
    return criar_cliente(motor_teste)


def parametros():
    return json.loads((PASTA_PADRAO / "parametros.json").read_text())


def test_origin_estranho_recebe_403_em_post_put_e_delete(cliente):
    for origem in ("http://evil.exemplo", "null"):
        ruim = {"Origin": origem}
        respostas = [cliente.post("/api/dados", files=arquivos_de_exemplo(), headers=ruim),
                     cliente.put("/api/parametros", json=parametros(), headers=ruim),
                     cliente.put("/api/estoque-parado/X", json={"status": "pendente"}, headers=ruim),
                     cliente.delete("/api/espaco", headers=ruim),
                     cliente.delete("/api/parametros", headers=ruim)]
        for r in respostas:
            assert r.status_code == 403 and r.json()["codigo"] == "origem_nao_permitida"
    s = cliente.get("/api/situacao", headers={"Origin": "http://evil.exemplo"})
    assert s.status_code == 200  # GET não é bloqueado pelo Origin
    assert s.json()["espaco"] == {"expira_em": None, "expirado": False}  # nada foi gravado


def test_frontend_propria_api_e_sem_origin_passam(cliente):
    assert cliente.put("/api/parametros", json=parametros()).status_code == 200  # sem Origin (curl)
    for origem in (FRONTEND, "http://127.0.0.1:8000", "http://localhost:8000"):
        ok = {"Origin": origem}
        assert cliente.put("/api/parametros", json=parametros(), headers=ok).status_code == 200
        assert cliente.post("/api/dados", files=arquivos_de_exemplo(), headers=ok).status_code == 200


def test_erros_422_nao_devolvem_o_valor_enviado(cliente):
    for corpo in ('{"orcamento_90_dias": "SEGREDO123456"}', '{"orcamento_90_dias": "SEGREDO123456"',
                  '{"campanhas": "SEGREDO123456"}'):
        r = cliente.put("/api/parametros", content=corpo, headers={"content-type": "application/json"})
        assert r.status_code == 422 and "SEGREDO" not in r.text
