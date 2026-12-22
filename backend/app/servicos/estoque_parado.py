"""Serviço de estoque parado. Recalculado a cada chamada; só o status da ação vem do banco."""
import pandas as pd
from sqlalchemy.orm import Session

from app.calculo.estoque_parado import classificar_estoque_parado
from app.calculo.parametros_estoque import calcular_parametros_por_sku
from app.esquemas.parametros import Parametros
from app.repositorios import acoes_repo
from app.servicos.entradas import Escopo, carregar_entradas, preparar

STATUS_PADRAO = "pendente"


def calcular_de_tabelas(tabelas: dict[str, pd.DataFrame], parametros: Parametros,
                        acoes: dict | None = None) -> dict:
    """Devolve {"detalhe", "totais", "data_referencia"}. `acoes` é {sku: ação gravada}."""
    data_ref, campanhas = preparar(tabelas, parametros)
    demanda = calcular_parametros_por_sku(
        tabelas["skus"], tabelas["vendas"], tabelas["estoque"], tabelas["compras"], campanhas,
        parametros.nivel_servico.model_dump(), data_ref)[["sku", "demanda_diaria"]]
    detalhe, totais = classificar_estoque_parado(
        tabelas["skus"], tabelas["estoque"], tabelas["vendas"], demanda, data_ref,
        limite_cobertura_dias=parametros.limite_cobertura_dias,
        desconto_maximo=parametros.desconto_maximo,
        custo_capital_ano=parametros.custo_capital_ano,
        custo_armazenagem_mes=parametros.custo_armazenagem_mes)
    acoes = acoes or {}
    detalhe["acao_status"] = detalhe["sku"].map(lambda s: acoes[s].status if s in acoes else STATUS_PADRAO)
    detalhe["acao_observacao"] = detalhe["sku"].map(lambda s: acoes[s].observacao if s in acoes else "")
    return {"detalhe": detalhe, "totais": totais, "data_referencia": data_ref}


def calcular(sessao: Session, escopo: Escopo) -> dict:
    tabelas, parametros = carregar_entradas(sessao, escopo)
    return calcular_de_tabelas(tabelas, parametros, acoes_repo.listar_acoes(sessao, escopo.espaco_id))
