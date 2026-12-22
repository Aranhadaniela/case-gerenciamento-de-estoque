"""O servidor sobe só em 127.0.0.1 e a configuração nova tem padrões seguros."""
from app import servidor
from app.config import Configuracoes


def test_servidor_usa_sempre_127_0_0_1(monkeypatch):
    chamado = {}
    monkeypatch.setattr(servidor.uvicorn, "run", lambda app, **kw: chamado.update(app=app, **kw))
    monkeypatch.setenv("API_PORT", "8123")
    monkeypatch.setenv("HOST", "0.0.0.0")  # nem uma variável de ambiente muda o endereço
    servidor.principal()
    assert chamado == {"app": "app.main:app", "host": "127.0.0.1", "port": 8123}


def test_padroes_da_configuracao(monkeypatch):
    for nome in ("FRONTEND_URL", "API_PORT", "MAX_UPLOAD_MB"):
        monkeypatch.delenv(nome, raising=False)
    c = Configuracoes(_env_file=None)
    assert (c.frontend_url, c.api_port, c.max_upload_mb) == ("http://localhost:5173", 8000, 25)
