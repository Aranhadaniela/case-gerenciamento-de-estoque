"""Situação do sistema: o que este visitante vê. Sempre responde (nunca dá 409)."""
from sqlalchemy.orm import Session

from app.repositorios import carga_repo, dados_repo, parametros_repo
from app.servicos.espacos import Visitante


def obter(sessao: Session, visitante: Visitante, ia_configurada: bool) -> dict:
    escopo = visitante.escopo
    skus = dados_repo.contar_skus(sessao, escopo.conjunto_id)
    carga = carga_repo.obter_ultima_carga(sessao, escopo.conjunto_id)
    return {
        "tem_dados": skus > 0,
        "tem_parametros": parametros_repo.obter_parametros(sessao, escopo.espaco_id) is not None,
        "data_referencia": dados_repo.maior_data(sessao, escopo.conjunto_id) if skus else None,
        "skus": skus,
        "ultima_carga": None if carga is None else {
            "carregada_em": carga.carregada_em, "arquivos": carga.arquivos, "ajustes": carga.ajustes},
        "demonstracao": carga_repo.tem_marca(carga, carga_repo.DEMONSTRACAO),
        "parametros_de_exemplo": carga_repo.tem_marca(carga, carga_repo.PARAMETROS_DE_EXEMPLO),
        "espaco": {"expira_em": visitante.expira_em, "expirado": visitante.expirado},
        "agente": {"configurado": ia_configurada, "liberado": visitante.cfg.ia_permitir_dados_proprios},
    }
