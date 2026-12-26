"""Configurações lidas de variáveis de ambiente (ou do arquivo backend/.env)."""
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PASTA_BACKEND = Path(__file__).resolve().parents[1]


class Configuracoes(BaseSettings):
    model_config = SettingsConfigDict(env_file=PASTA_BACKEND / ".env", extra="ignore")

    database_url: str | None = None
    database_url_teste: str | None = None
    frontend_url: str = "http://localhost:5173"  # único endereço aceito pelo CORS
    api_port: int = 8000
    # Pasta das telas já montadas (o container define). Vazio, a API não serve telas: em desenvolvimento, é o Vite.
    pasta_telas: Path | None = None
    max_upload_mb: int = 25  # por arquivo
    # Agente de IA (formato /chat/completions da OpenAI). Sem modelo e chave, o resto do app funciona.
    ia_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    ia_modelo: str | None = None
    ia_chave: SecretStr | None = None
    ia_permitir_dados_proprios: bool = False
    ia_rodadas_por_espaco_dia: int = 5  # nas últimas 24 horas
    ia_rodadas_por_dia: int = 20        # todos os espaços somados
    # Espaço por visitante
    espaco_horas: int = Field(24, ge=1)  # validade, contada do último uso
    limite_espacos_com_dados: int = 10   # espaços com CSVs próprios ao mesmo tempo
    cookie_secure: bool = True           # false só em desenvolvimento (HTTP)


def obter_configuracoes() -> Configuracoes:
    return Configuracoes()
