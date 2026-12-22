"""Situação do sistema: o que já foi carregado. Sempre responde (nunca dá 409)."""
from sqlalchemy.orm import Session

from app.repositorios import carga_repo, dados_repo


def obter(sessao: Session) -> dict:
    contagem = dados_repo.contar_linhas(sessao)
    tem_dados = contagem["skus"] > 0
    carga = carga_repo.obter_ultima_carga(sessao)
    return {
        "tem_dados": tem_dados,
        "tem_parametros": contagem["parametros"] > 0,
        "data_referencia": dados_repo.maior_data(sessao) if tem_dados else None,
        "skus": contagem["skus"],
        "ultima_carga": None if carga is None else {
            "carregada_em": carga.carregada_em, "arquivos": carga.arquivos, "ajustes": carga.ajustes},
    }
