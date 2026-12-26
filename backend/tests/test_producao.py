"""Entrada do container, telas servidas pela API, Origin em HTTPS e URL do banco. Sem banco e sem rede."""
import pytest
from fastapi.testclient import TestClient

from app import producao
from app.banco import criar_motor, normalizar_url
from app.main import criar_app

URL = "postgresql://usuario:SEGREDO123@servidor.interno:5432/estoque"
BOAS = {"DATABASE_URL": URL, "FRONTEND_URL": "https://exemplo.up.railway.app", "COOKIE_SECURE": "true"}


@pytest.fixture
def ambiente(monkeypatch):
    def definir(**troca):
        valores = BOAS | troca
        for nome in (*BOAS, "PORT", "MAX_UPLOAD_MB", "IA_RODADAS_POR_DIA", "PASTA_TELAS"):
            monkeypatch.delenv(nome, raising=False)
        for nome, valor in valores.items():
            monkeypatch.setenv(nome, valor)
        return valores

    return definir


@pytest.mark.parametrize("original", ["postgresql://u:p@h:5432/b", "postgres://u:p@h:5432/b",
                                      "postgresql+psycopg://u:p@h:5432/b"])
def test_url_do_banco_em_qualquer_formato(original):
    url = normalizar_url(original)
    assert url.drivername == "postgresql+psycopg" and url.password == "p" and "sslmode" not in url.query
    assert criar_motor(original).driver == "psycopg"


def test_ssl_da_url_e_senha_com_simbolos_ficam_como_vieram():
    url = normalizar_url("postgresql://u:a%40b%2F@h/b?sslmode=verify-full")
    assert url.password == "a@b/" and url.query["sslmode"] == "verify-full"


def test_configuracao_boa(ambiente):
    cfg, porta = producao.conferir(ambiente(PORT="9123"))
    assert porta == 9123 and cfg.cookie_secure
    assert producao.conferir(ambiente(FRONTEND_URL="http://localhost:8088"))[1] == 8000


@pytest.mark.parametrize("troca,nome", [
    ({"DATABASE_URL": ""}, "DATABASE_URL"),
    ({"FRONTEND_URL": " "}, "FRONTEND_URL"),
    ({"DATABASE_URL": "SEGREDO123"}, "DATABASE_URL"),
    ({"DATABASE_URL": "mysql://u:SEGREDO123@h/b"}, "DATABASE_URL"),
    ({"FRONTEND_URL": "http://SEGREDO123.exemplo"}, "FRONTEND_URL"),
    ({"FRONTEND_URL": "https://exemplo.app/SEGREDO123"}, "FRONTEND_URL"),
    ({"FRONTEND_URL": "https://exemplo.app:443"}, "FRONTEND_URL"),
    ({"COOKIE_SECURE": "false"}, "COOKIE_SECURE"),
    ({"MAX_UPLOAD_MB": "SEGREDO123"}, "MAX_UPLOAD_MB"),
    ({"IA_RODADAS_POR_DIA": "SEGREDO123"}, "IA_RODADAS_POR_DIA"),
    ({"PORT": "SEGREDO123"}, "PORT"),
])
def test_configuracao_ruim_para_o_app_sem_mostrar_valores(ambiente, monkeypatch, caplog, troca, nome):
    ambiente(**troca)
    monkeypatch.setitem(producao.Configuracoes.model_config, "env_file", None)
    monkeypatch.setattr(producao.uvicorn, "run", lambda *a, **k: pytest.fail("não podia subir"))
    monkeypatch.setattr(producao, "esperar_banco", lambda url: None)
    with pytest.raises(SystemExit) as saida:
        producao.principal()
    assert saida.value.code == 1
    assert nome in caplog.text and "SEGREDO123" not in caplog.text


def test_container_escuta_em_todas_as_interfaces(ambiente, monkeypatch):
    ambiente(PORT="9123")
    monkeypatch.setitem(producao.Configuracoes.model_config, "env_file", None)
    monkeypatch.setattr(producao, "esperar_banco", lambda url: None)
    chamado = {}
    monkeypatch.setattr(producao.uvicorn, "run", lambda app, **kw: chamado.update(app=app, **kw))
    producao.principal()
    assert chamado == {"app": "app.main:app", "host": "0.0.0.0", "port": 9123, "workers": 1}


def test_banco_fora_do_ar_para_sem_mostrar_a_url(caplog):
    with pytest.raises(producao.ConfiguracaoInvalida) as erro:
        producao.esperar_banco("postgresql://u:SEGREDO123@127.0.0.1:1/b", tentativas=2, espera=0)
    assert "SEGREDO123" not in str(erro.value) + caplog.text and "127.0.0.1" not in caplog.text


@pytest.fixture
def com_telas(ambiente, monkeypatch, tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("ok")
    (tmp_path / "index.html").write_text("<title>telas</title>")
    ambiente()
    monkeypatch.setenv("PASTA_TELAS", str(tmp_path))
    return TestClient(criar_app())  # sem `with`: não abre o banco


@pytest.mark.parametrize("caminho", ["/", "/compras", "/skus/SKU-001", "/skus/A.1/", "/endereco-errado"])
def test_recarregar_uma_tela_devolve_a_pagina(com_telas, caminho):
    r = com_telas.get(caminho)
    assert r.status_code == 200 and "telas" in r.text and r.headers["cache-control"] == "no-cache"


@pytest.mark.parametrize("metodo", ["GET", "HEAD", "POST", "PUT", "DELETE"])
@pytest.mark.parametrize("caminho", ["/api", "/api/", "/api/nao-existe", "/api/compras-sugeridas/x/y"])
def test_endereco_errado_em_api_continua_404(com_telas, metodo, caminho):
    r = com_telas.request(metodo, caminho)
    assert r.status_code == 404 and r.headers["content-type"] == "application/json"


def test_arquivos_docs_e_saude(com_telas):
    assert com_telas.get("/assets/app.js").text == "ok"
    assert com_telas.get("/assets/nao-existe.js").status_code == 404
    assert com_telas.post("/compras").status_code == 404
    assert "swagger" in com_telas.get("/docs").text
    r = com_telas.get("/api/saude")
    assert r.json() == {"status": "ok"} and "set-cookie" not in r.headers


def test_sem_pasta_de_telas_nada_muda(ambiente):
    ambiente()
    assert TestClient(criar_app()).get("/compras").status_code == 404


def test_origin_com_o_endereco_publico_em_https(ambiente):
    ambiente()
    cliente = TestClient(criar_app())
    # Rota que não existe: passa pela checagem de Origin sem tocar no banco.
    def status(origem):
        return cliente.post("/api/nao-existe", headers={"Origin": origem}).status_code

    assert status("https://exemplo.up.railway.app") == 404
    for outra in ("http://exemplo.up.railway.app", "https://outro.up.railway.app", "null"):
        assert status(outra) == 403
