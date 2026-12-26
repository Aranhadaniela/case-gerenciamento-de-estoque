from fastapi import APIRouter

roteador = APIRouter(tags=["situação"])


@roteador.get("/saude", summary="O app está no ar")
def saude() -> dict[str, str]:
    """Só confirma que o processo responde. Não consulta o banco nem cria espaço."""
    return {"status": "ok"}
