"""Serviço de compras sugeridas em 90 dias. Recalculado a cada chamada (nada é salvo)."""
import pandas as pd
from sqlalchemy.orm import Session

from app.calculo.campanha import calcular_fatores
from app.calculo.compras import planejar_compras
from app.calculo.demanda import montar_grade
from app.calculo.parametros_estoque import aplicar_niveis_de_servico, montar_base_por_sku
from app.esquemas.parametros import Parametros
from app.servicos.entradas import Escopo, carregar_entradas, preparar


def preparar_compras(tabelas: dict[str, pd.DataFrame], parametros: Parametros) -> dict:
    """Parte que NÃO depende do nível de serviço (feita uma vez, mesmo com vários cenários):
    base por SKU (ABC, demanda, lead time), fatores das campanhas, estoque atual e pedidos em aberto."""
    data_ref, campanhas = preparar(tabelas, parametros)
    skus, vendas, estoque, compras = tabelas["skus"], tabelas["vendas"], tabelas["estoque"], tabelas["compras"]
    base = montar_base_por_sku(skus, vendas, estoque, compras, campanhas, data_ref)
    # Fator das campanhas: usa o histórico de TODOS os SKUs (ativos e descontinuados).
    grade = montar_grade(list(skus["sku"]), vendas, estoque, campanhas, estoque["data"].min(), data_ref)
    fatores = calcular_fatores(grade, [(c.nome, c.inicio, c.fim) for c in parametros.campanhas])
    return {
        "data_ref": data_ref, "base": base, "fatores": fatores, "skus": skus,
        "estoque_atual": estoque[estoque["data"] == data_ref].set_index("sku")["estoque_disponivel"],
        "abertos": compras[compras["data_recebimento"].isna()][["po_id", "sku", "quantidade", "data_pedido"]],
    }


def compras_do_cenario(contexto: dict, parametros: Parametros, niveis_servico: dict[str, float] | None = None,
                       trilha_skus=()) -> dict:
    """Roda as compras com os níveis de serviço dados (por padrão, os dos parâmetros)."""
    niveis = niveis_servico or parametros.nivel_servico.model_dump()
    por_sku = aplicar_niveis_de_servico(contexto["base"], niveis)
    resultado = planejar_compras(
        por_sku, contexto["skus"], contexto["estoque_atual"], contexto["abertos"], contexto["fatores"],
        contexto["data_ref"], orcamento=parametros.orcamento_90_dias, revisao_dias=parametros.periodo_revisao_dias,
        limite_cobertura_dias=parametros.limite_cobertura_dias, trilha_skus=set(trilha_skus))
    resultado["data_referencia"] = contexto["data_ref"]
    resultado["parametros_sku"] = por_sku
    return resultado


def calcular_de_tabelas(tabelas: dict[str, pd.DataFrame], parametros: Parametros, trilha_skus=()) -> dict:
    """Devolve sugestoes, nao_avaliados, alertas, totais, fatores_campanha, trilhas (só dos SKUs
    pedidos em `trilha_skus`), descontinuados_ignorados, skus_avaliados e data_referencia."""
    return compras_do_cenario(preparar_compras(tabelas, parametros), parametros, trilha_skus=trilha_skus)


def calcular(sessao: Session, escopo: Escopo, trilha_skus=()) -> dict:
    return calcular_de_tabelas(*carregar_entradas(sessao, escopo), trilha_skus=trilha_skus)
