"""Serviço de rupturas e venda perdida (estimativa). Recalculado a cada chamada."""
import pandas as pd
from sqlalchemy.orm import Session

from app.calculo.demanda import montar_grade
from app.calculo.ruptura import estimar_venda_perdida, resumir_venda_perdida
from app.esquemas.parametros import Parametros
from app.servicos.entradas import Escopo, carregar_entradas, preparar


def calcular_de_tabelas(tabelas: dict[str, pd.DataFrame], parametros: Parametros) -> dict:
    """Devolve {"por_sku", "dias", "totais", "data_referencia"}. Só SKUs ativos."""
    data_ref, campanhas = preparar(tabelas, parametros)
    ativos = tabelas["skus"][tabelas["skus"]["status"] == "ativo"]
    estoque = tabelas["estoque"]
    grade = montar_grade(list(ativos["sku"]), tabelas["vendas"], estoque, campanhas,
                         estoque["data"].min(), data_ref)
    dias = estimar_venda_perdida(grade)
    por_sku, totais = resumir_venda_perdida(dias, ativos, data_ref)
    return {"por_sku": por_sku, "dias": dias, "totais": totais, "data_referencia": data_ref}


def calcular(sessao: Session, escopo: Escopo) -> dict:
    return calcular_de_tabelas(*carregar_entradas(sessao, escopo))
