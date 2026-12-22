"""Passos comuns dos serviços de cálculo: carregar do banco e preparar a data de referência."""
from typing import NamedTuple

import pandas as pd
from sqlalchemy.orm import Session

from app.dados.limpeza import data_de_referencia
from app.esquemas.parametros import Parametros
from app.repositorios import dados_repo, parametros_repo
from app.servicos.excecoes import DadosNaoCarregados, ParametrosAusentes


# Id que não existe (a numeração começa em 1): quem não tem espaço ou dados lê vazio.
NENHUM = 0


class Escopo(NamedTuple):
    """De onde ler: o conjunto de dados em uso e o espaço dono dos parâmetros e decisões."""

    conjunto_id: int
    espaco_id: int


def carregar_entradas(sessao: Session, escopo: Escopo) -> tuple[dict[str, pd.DataFrame], Parametros]:
    """Lê tabelas e parâmetros. Levanta erro claro se faltar algum."""
    tabelas = dados_repo.ler_tabelas(sessao, escopo.conjunto_id)
    if tabelas["skus"].empty:
        raise DadosNaoCarregados()
    parametros = parametros_repo.obter_parametros(sessao, escopo.espaco_id)
    if parametros is None:
        raise ParametrosAusentes()
    return tabelas, parametros


def preparar(tabelas: dict[str, pd.DataFrame], parametros: Parametros
             ) -> tuple[pd.Timestamp, list[tuple]]:
    """Devolve (data de referência, campanhas como [(inicio, fim)])."""
    data_ref = data_de_referencia(tabelas["vendas"], tabelas["estoque"])
    return data_ref, [(c.inicio, c.fim) for c in parametros.campanhas]
