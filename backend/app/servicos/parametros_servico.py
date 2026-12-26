"""Serviço dos parâmetros: validação (Pydantic) e gravação."""
from sqlalchemy.orm import Session

from app.esquemas.parametros import Parametros
from app.repositorios import carga_repo, parametros_repo


def parametros_de_json(conteudo: bytes) -> Parametros:
    """Levanta pydantic.ValidationError se o JSON não obedecer às regras."""
    return Parametros.model_validate_json(conteudo)


def salvar(sessao: Session, espaco_id: int, parametros: Parametros, conjunto_id: int | None = None) -> None:
    """Com `conjunto_id`: salvar é conferir, e o aviso de "parâmetros de exemplo" sai da carga em uso."""
    try:
        parametros_repo.salvar_parametros(sessao, espaco_id, parametros)
        if conjunto_id is not None:
            carga_repo.marcar(sessao, conjunto_id, carga_repo.PARAMETROS_DE_EXEMPLO, ligada=False)
        sessao.commit()
    except Exception:
        sessao.rollback()
        raise


def obter(sessao: Session, espaco_id: int) -> Parametros | None:
    return parametros_repo.obter_parametros(sessao, espaco_id)
