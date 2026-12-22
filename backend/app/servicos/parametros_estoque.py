"""Serviço: lê os dados do banco e calcula demanda, lead time, estoque de segurança e
ponto de pedido por SKU. O resultado é recalculado a cada chamada (nunca é salvo)."""
import pandas as pd
from sqlalchemy.orm import Session

from app.calculo.parametros_estoque import calcular_parametros_por_sku
from app.esquemas.parametros import Parametros
from app.servicos.entradas import Escopo, carregar_entradas, preparar


def calcular_de_tabelas(tabelas: dict[str, pd.DataFrame], parametros: Parametros
                        ) -> tuple[pd.DataFrame, pd.Timestamp]:
    """Devolve (tabela por SKU, data de referência)."""
    data_ref, campanhas = preparar(tabelas, parametros)
    resultado = calcular_parametros_por_sku(
        skus=tabelas["skus"], vendas=tabelas["vendas"], estoque=tabelas["estoque"],
        compras=tabelas["compras"],
        campanhas=campanhas,
        niveis_servico=parametros.nivel_servico.model_dump(), data_ref=data_ref)
    return resultado, data_ref


def calcular(sessao: Session, escopo: Escopo) -> tuple[pd.DataFrame, pd.Timestamp]:
    tabelas, parametros = carregar_entradas(sessao, escopo)
    return calcular_de_tabelas(tabelas, parametros)
