"""Configurações lidas de variáveis de ambiente (ou do arquivo backend/.env)."""
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PASTA_BACKEND = Path(__file__).resolve().parents[1]


class Configuracoes(BaseSettings):
    model_config = SettingsConfigDict(env_file=PASTA_BACKEND / ".env", extra="ignore")

    database_url: str | None = None
    database_url_teste: str | None = None
    frontend_url: str = "http://localhost:5173"  # único endereço aceito pelo CORS
    api_port: int = 8000
    max_upload_mb: int = 25  # por arquivo
    # Espaço por visitante
    espaco_horas: int = Field(24, ge=1)  # validade, contada do último uso
    limite_espacos_com_dados: int = 10   # espaços com CSVs próprios ao mesmo tempo
    cookie_secure: bool = True           # false só em desenvolvimento (HTTP)


def obter_configuracoes() -> Configuracoes:
    return Configuracoes()
