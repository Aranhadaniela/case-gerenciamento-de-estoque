"""Serviço dos parâmetros: validação (Pydantic) e gravação."""
from sqlalchemy.orm import Session

from app.esquemas.parametros import Parametros
from app.repositorios import parametros_repo


def parametros_de_json(conteudo: bytes) -> Parametros:
    """Levanta pydantic.ValidationError se o JSON não obedecer às regras."""
    return Parametros.model_validate_json(conteudo)


def salvar(sessao: Session, espaco_id: int, parametros: Parametros) -> None:
    try:
        parametros_repo.salvar_parametros(sessao, espaco_id, parametros)
        sessao.commit()
    except Exception:
        sessao.rollback()
        raise


def obter(sessao: Session, espaco_id: int) -> Parametros | None:
    return parametros_repo.obter_parametros(sessao, espaco_id)
