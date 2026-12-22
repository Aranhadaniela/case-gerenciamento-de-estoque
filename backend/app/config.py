"""Configurações lidas de variáveis de ambiente (ou do arquivo backend/.env)."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PASTA_BACKEND = Path(__file__).resolve().parents[1]


class Configuracoes(BaseSettings):
    model_config = SettingsConfigDict(env_file=PASTA_BACKEND / ".env", extra="ignore")

    database_url: str | None = None
    database_url_teste: str | None = None
    frontend_url: str = "http://localhost:5173"  # único endereço aceito pelo CORS
    api_port: int = 8000
    max_upload_mb: int = 25  # por arquivo


def obter_configuracoes() -> Configuracoes:
    return Configuracoes()
