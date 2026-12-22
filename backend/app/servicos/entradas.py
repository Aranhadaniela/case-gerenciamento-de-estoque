"""Passos comuns dos serviços de cálculo: carregar do banco e preparar a data de referência."""
import pandas as pd
from sqlalchemy.orm import Session

from app.dados.limpeza import data_de_referencia
from app.esquemas.parametros import Parametros
from app.repositorios import dados_repo, parametros_repo
from app.servicos.excecoes import DadosNaoCarregados, ParametrosAusentes


def carregar_entradas(sessao: Session) -> tuple[dict[str, pd.DataFrame], Parametros]:
    """Lê tabelas e parâmetros. Levanta erro claro se faltar algum."""
    tabelas = dados_repo.ler_tabelas(sessao)
    if tabelas["skus"].empty:
        raise DadosNaoCarregados()
    parametros = parametros_repo.obter_parametros(sessao)
    if parametros is None:
        raise ParametrosAusentes()
    return tabelas, parametros


def preparar(tabelas: dict[str, pd.DataFrame], parametros: Parametros
             ) -> tuple[pd.Timestamp, list[tuple]]:
    """Devolve (data de referência, campanhas como [(inicio, fim)])."""
    data_ref = data_de_referencia(tabelas["vendas"], tabelas["estoque"])
    return data_ref, [(c.inicio, c.fim) for c in parametros.campanhas]
