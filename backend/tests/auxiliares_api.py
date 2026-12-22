"""Ajudas dos testes da API: cliente HTTP ligado ao estoque_teste e envio dos dados de exemplo."""
import json

from fastapi.testclient import TestClient

from app.banco import Base, criar_fabrica_sessoes
from app.dados.leitor import ARQUIVOS
from app.dependencias import obter_sessao
from app.main import criar_app
from scripts.gerar_exemplo import PASTA_PADRAO

FRONTEND = "http://localhost:5173"


def sem_nan(texto: str):
    """Lê JSON recusando NaN/Infinity (que não são JSON válido)."""
    def recusar(valor):
        raise ValueError(f"valor inválido no JSON: {valor}")
    return json.loads(texto, parse_constant=recusar)


def criar_cliente(motor) -> TestClient:
    from app import modelos  # noqa: F401
    Base.metadata.drop_all(motor)
    Base.metadata.create_all(motor)
    fabrica = criar_fabrica_sessoes(motor)
    app = criar_app(FRONTEND)

    def sessao_de_teste():
        with fabrica() as s:
            yield s

    app.dependency_overrides[obter_sessao] = sessao_de_teste
    return TestClient(app, raise_server_exceptions=False)


def arquivos_de_exemplo() -> dict:
    return {nome: (arq, (PASTA_PADRAO / arq).read_bytes(), "text/csv") for nome, (arq, _) in ARQUIVOS.items()}


def enviar_exemplo(cliente: TestClient):
    r = cliente.post("/api/dados", files=arquivos_de_exemplo())
    assert r.status_code == 200, r.text
    p = cliente.put("/api/parametros", json=json.loads((PASTA_PADRAO / "parametros.json").read_text()))
    assert p.status_code == 200, p.text
