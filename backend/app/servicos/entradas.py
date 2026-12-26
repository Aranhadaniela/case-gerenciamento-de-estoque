"""Passos comuns dos serviços de cálculo: carregar do banco e preparar a data de referência."""
from typing import NamedTuple

import pandas as pd
from sqlalchemy.orm import Session

from app.calculo.constantes import DATA_MAXIMA, DATA_MINIMA, MAX_PERIODO_REVISAO_DIAS
from app.dados.limpeza import data_de_referencia
from app.esquemas.parametros import Parametros
from app.repositorios import dados_repo, parametros_repo
from app.servicos.excecoes import DadosNaoCarregados, ParametrosAusentes, ParametrosForaDosLimites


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
    _conferir_gravados(parametros)
    return tabelas, parametros


def _conferir_gravados(p: Parametros) -> None:
    """O que já está gravado é lido sem validar (ver parametros_repo). Um período de revisão enorme ou uma
    campanha no ano 1 estouram as datas do cálculo: recusa com mensagem, em vez de erro 500."""
    datas = [d for c in p.campanhas for d in (c.inicio, c.fim)]
    if p.periodo_revisao_dias > MAX_PERIODO_REVISAO_DIAS or not all(DATA_MINIMA <= d <= DATA_MAXIMA for d in datas):
        raise ParametrosForaDosLimites()


def preparar(tabelas: dict[str, pd.DataFrame], parametros: Parametros
             ) -> tuple[pd.Timestamp, list[tuple]]:
    """Devolve (data de referência, campanhas como [(inicio, fim)])."""
    data_ref = data_de_referencia(tabelas["vendas"], tabelas["estoque"])
    return data_ref, [(c.inicio, c.fim) for c in parametros.campanhas]
