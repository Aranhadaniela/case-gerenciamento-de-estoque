"""Ajudas dos testes da API: cliente HTTP ligado ao estoque_teste e envio dos dados de exemplo."""
import json

from fastapi.testclient import TestClient

from app.banco import criar_fabrica_sessoes
from app.config import Configuracoes, obter_configuracoes
from app.dados.leitor import ARQUIVOS
from app.dependencias import obter_sessao
from app.main import criar_app
from app.rotas.agente import obter_cliente_ia
from scripts.gerar_exemplo import PASTA_PADRAO
from tests.banco_de_teste import limpar_banco
from tests.modelo_falso import ModeloFalso

FRONTEND = "http://localhost:5173"


def sem_nan(texto: str):
    """Lê JSON recusando NaN/Infinity (que não são JSON válido)."""
    def recusar(valor):
        raise ValueError(f"valor inválido no JSON: {valor}")
    return json.loads(texto, parse_constant=recusar)


def criar_cliente(motor) -> TestClient:
    """App de teste com o banco vazio."""
    limpar_banco(motor)
    fabrica = criar_fabrica_sessoes(motor)
    app = criar_app(FRONTEND)

    def sessao_de_teste():
        with fabrica() as s:
            yield s

    app.dependency_overrides[obter_sessao] = sessao_de_teste
    # O agente nunca usa a chave do .env nos testes: modelo falso, e o envio à IA começa bloqueado.
    app.dependency_overrides[obter_cliente_ia] = lambda: ModeloFalso().cliente
    cliente = TestClient(app, raise_server_exceptions=False)
    configurar(cliente)
    return cliente


def configurar(cliente: TestClient, **troca) -> None:
    """Troca as configurações da aplicação (nunca lê o .env). Os testes usam HTTP: cookie sem Secure."""
    cfg = Configuracoes(_env_file=None, **({"ia_permitir_dados_proprios": False, "ia_modelo": None,
                                            "ia_chave": None, "cookie_secure": False} | troca))
    cliente.app.dependency_overrides[obter_configuracoes] = lambda: cfg


def outro_visitante(cliente: TestClient) -> TestClient:
    """Mesma API, outro navegador (sem cookie)."""
    return TestClient(cliente.app, raise_server_exceptions=False)


def parametros_de_exemplo(**troca) -> dict:
    return json.loads((PASTA_PADRAO / "parametros.json").read_text()) | troca


def arquivos_de_exemplo() -> dict:
    return {nome: (arq, (PASTA_PADRAO / arq).read_bytes(), "text/csv") for nome, (arq, _) in ARQUIVOS.items()}


# Recorte para os testes que repetem muitas leituras e não conferem contas. Tem a compra "agora"
# (SKU-015) e um item parado (SKU-027).
SKUS_DO_RECORTE = {f"SKU-{n:03d}" for n in (1, 2, 3, 4, 5, 6, 15, 27)}


def arquivos_recortados() -> dict:
    saida = {}
    for nome, (arq, dado, tipo) in arquivos_de_exemplo().items():
        cabecalho, *linhas = dado.decode().splitlines()
        if "sku" in cabecalho.split(","):  # fornecedores.csv não tem SKU
            coluna = cabecalho.split(",").index("sku")
            linhas = [l for l in linhas if l.split(",")[coluna] in SKUS_DO_RECORTE]
        saida[nome] = (arq, ("\n".join([cabecalho, *linhas]) + "\n").encode(), tipo)
    return saida


def enviar_exemplo(cliente: TestClient, arquivos: dict | None = None):
    r = cliente.post("/api/dados", files=arquivos or arquivos_de_exemplo())
    assert r.status_code == 200, r.text
    p = cliente.put("/api/parametros", json=parametros_de_exemplo())
    assert p.status_code == 200, p.text


CONFIRMA = {"confirmo_envio_ia": True}
