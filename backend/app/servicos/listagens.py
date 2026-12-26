"""Listagens da API (compras, rupturas, estoque parado).

Regra: os FILTROS vêm DEPOIS dos cálculos. O orçamento, as aprovações e as classes são calculados
com todos os SKUs; o filtro só escolhe quais linhas mostrar e recalcula os totais dessas linhas.
"""
import pandas as pd
from sqlalchemy.orm import Session

from app.calculo.abc import classificar_abc
from app.calculo.compras import (GRUPO_AGORA, GRUPO_FORA, GRUPO_PROXIMAS, classificar_grupo,
                                 resumir_grupos)
from app.calculo.estoque_parado import resumir_detalhe
from app.calculo.orcamento import MOTIVO_DEPENDE, MOTIVO_MARGEM, MOTIVO_SALDO
from app.calculo.ruptura import OBSERVACAO as OBSERVACAO_RUPTURA
from app.calculo.ruptura import lista_do_periodo, totalizar
from app.esquemas.parametros import Parametros
from app.repositorios import acoes_repo, dados_repo
from app.servicos import compras as servico_compras
from app.servicos import estoque_parado as servico_parado
from app.servicos import rupturas as servico_rupturas
from app.servicos.aprovadas import Aprovadas
from app.servicos.aprovadas import do_espaco as aprovadas_do_espaco
from app.servicos.entradas import Escopo, carregar_entradas
from app.servicos.excecoes import DadosNaoCarregados, SkuNaoEncontrado

OBSERVACAO_COMPRAS = (
    "Estimativa: a simulação supõe que todas as sugestões serão compradas; o orçamento é aplicado depois, "
    "pela margem protegida por real gasto. Pedidos em aberto não consomem o orçamento. A data em que o "
    "estoque acaba é só informação: projeta o estoque com os pedidos em aberto e as sugestões anteriores do "
    "mesmo SKU, sem contar a própria sugestão.")

CODIGO_MOTIVO_ORCAMENTO = {MOTIVO_MARGEM: "margem_negativa_ou_zero", MOTIVO_SALDO: "nao_cabe_no_saldo",
                           MOTIVO_DEPENDE: "depende_da_compra_anterior"}
CODIGO_NAO_AVALIADO = {"sem demanda conhecida": "sem_demanda_conhecida", "sem lead time": "sem_lead_time",
                       "sem leitura de estoque": "sem_leitura_de_estoque"}
DECISAO_PARA_DECIDIR = ("pendente", "em_analise")


def so_para_decidir(parados: pd.DataFrame) -> pd.DataFrame:
    """Itens parados ainda sem decisão. Usado aqui e na Visão geral, para os dois números baterem."""
    return parados[parados["acao_status"].isin(DECISAO_PARA_DECIDIR)]


def cadastro_com_classe(tabelas: dict[str, pd.DataFrame], data_ref: pd.Timestamp) -> pd.DataFrame:
    """sku, descricao, marca, categoria, fornecedor, status e classe ABC de todos os SKUs."""
    cad = tabelas["skus"][["sku", "descricao", "marca", "categoria", "fornecedor", "status"]]
    abc = classificar_abc(list(cad["sku"]), tabelas["vendas"], data_ref)[["sku", "classe"]]
    return cad.merge(abc, on="sku")


def juntar_cadastro(df: pd.DataFrame, cadastro: pd.DataFrame) -> pd.DataFrame:
    """Acrescenta as colunas do cadastro que o df ainda não tem."""
    novas = ["sku"] + [c for c in cadastro.columns if c not in df.columns]
    return df.merge(cadastro[novas], on="sku", how="left")


def filtrar(df: pd.DataFrame, fornecedor=None, categoria=None, classe=None) -> pd.DataFrame:
    for coluna, valor in (("fornecedor", fornecedor), ("categoria", categoria), ("classe", classe)):
        if valor is not None:
            df = df[df[coluna] == valor]
    return df


# ------------------------------------------------------------------ compras

def sugestoes_enriquecidas(resultado: dict, cadastro: pd.DataFrame,
                           aprovadas: frozenset[str] = frozenset()) -> pd.DataFrame:
    """Sugestões com grupo, descrição e categoria. Só acrescenta informação; nada é recalculado."""
    s = juntar_cadastro(resultado["sugestoes"], cadastro)
    primeiro_dia = resultado["data_referencia"] + pd.Timedelta(days=1)
    s["grupo"] = [classificar_grupo(sit, d, primeiro_dia) for sit, d in zip(s["situacao"], s["data_pedido"])]
    # dtype=bool mesmo sem nenhuma sugestão: um filtro vazio de outro tipo apagaria as colunas
    s["ja_aprovada"] = pd.Series([f"{sku}#{int(ordem)}" in aprovadas for sku, ordem in zip(s["sku"], s["ordem_no_sku"])],
                                 index=s.index, dtype=bool)
    return s


def registro_da_sugestao(r: pd.Series, revisao_dias: int) -> dict:
    protegida = r["unidades_protegidas"] > 1e-9
    caixa = bool(r["caixa"])
    return {
        "sku": r["sku"], "descricao": r["descricao"], "categoria": r["categoria"], "fornecedor": r["fornecedor"],
        "classe": r["classe"], "grupo": r["grupo"], "ja_aprovada": bool(r["ja_aprovada"]),
        "motivo_orcamento": CODIGO_MOTIVO_ORCAMENTO.get(r["motivo_orcamento"]) if r["motivo_orcamento"] else None,
        "ordem_aprovacao": None if pd.isna(r["ordem_aprovacao"]) else int(r["ordem_aprovacao"]),
        "data_limite": r["data_pedido"], "chegada_prevista": r["chegada_prevista"],
        "data_estoque_acaba": r["data_estoque_acaba"], "chega_depois_da_falta": bool(r["chega_depois_da_falta"]),
        "quantidade_unidades": int(r["quantidade_unidades"]),
        "caixas": int(r["quantidade_unidade_compra"]) if caixa else None,
        "unidades_por_caixa": 12 if caixa else None,
        "unidade_compra": r["unidade_compra"], "valor": r["valor"],
        "unidades_protegidas": r["unidades_protegidas"], "margem_protegida": r["margem_protegida"],
        "prioridade": r["prioridade"],
        "motivo": {"codigo": "ponto_de_pedido" if protegida else "reforco_estoque_seguranca",
                   "posicao": r["posicao"], "ponto_pedido": r["ponto_pedido_dia"],
                   "lead_time_dias": int(r["lead_dias"]), "revisao_dias": int(revisao_dias),
                   "campanhas": list(r["campanhas"])},
        "alertas": list(r["alertas"]),
    }


def totais_de_compras(s: pd.DataFrame, geral: dict | None) -> dict:
    """`geral` = totais da etapa 4 (orçamento e saldo existem só no total geral)."""
    r = resumir_grupos(s)
    out = {
        "orcamento": geral["orcamento"] if geral else None, "valor_usado": r["valor_usado"],
        "saldo": geral["saldo"] if geral else None, "necessidade_total": r["necessidade_total"],
        "margem_protegida": r["margem_protegida"], "margem_em_risco": r["margem_em_risco"],
        "sugestoes": r["sugestoes"], "grupos": r["grupos"]}
    if geral:
        out |= {k: geral[k] for k in ("skus_todas_aprovadas", "skus_parte_aprovada", "skus_nenhuma_aprovada")}
    return out


def listar_compras(resultado: dict, tabelas: dict, parametros: Parametros, fornecedor=None, categoria=None,
                   classe=None, grupo=None, aprovadas: Aprovadas = Aprovadas()) -> dict:
    data_ref = resultado["data_referencia"]
    cadastro = cadastro_com_classe(tabelas, data_ref)
    s = sugestoes_enriquecidas(resultado, cadastro, aprovadas.ids)
    filtrado = filtrar(s, fornecedor, categoria, classe)
    if grupo is not None:
        filtrado = filtrado[filtrado["grupo"] == grupo]
    filtrado = filtrado.sort_values(["data_pedido", "sku", "ordem_no_sku"])

    na = juntar_cadastro(resultado["nao_avaliados"], cadastro)
    na = filtrar(na, fornecedor, categoria, classe)
    nao_avaliados = [{"sku": r["sku"], "descricao": r["descricao"],
                      "motivos": [CODIGO_NAO_AVALIADO[m] for m in r["motivo"].split(", ")]}
                     for _, r in na.iterrows()]
    geral = resultado["totais"]
    return {
        "data_referencia": data_ref,
        "totais": totais_de_compras(s, geral),
        "totais_filtro": totais_de_compras(filtrado, None),
        "sugestoes": [registro_da_sugestao(r, parametros.periodo_revisao_dias) for _, r in filtrado.iterrows()],
        "nao_avaliados": nao_avaliados,
        "pedidos_aprovados_antes_da_mudanca": aprovadas.pedidos_antes_da_mudanca,
        "fatores_campanha": resultado["fatores_campanha"],
        "alertas": [{"codigo": a["tipo"], "sku": a["sku"], "mensagem": a["mensagem"]} for a in resultado["alertas"]],
        "pedidos_em_aberto": geral["pedidos_em_aberto"],
        "descontinuados_ignorados": resultado["descontinuados_ignorados"],
        "observacao": OBSERVACAO_COMPRAS,
    }


def compras(sessao: Session, escopo: Escopo, **filtros) -> dict:
    tabelas, parametros = carregar_entradas(sessao, escopo)
    resultado = servico_compras.calcular_de_tabelas(tabelas, parametros)
    feitas = aprovadas_do_espaco(sessao, escopo, tabelas, parametros)
    return listar_compras(resultado, tabelas, parametros, aprovadas=feitas, **filtros)


# ------------------------------------------------------------------ rupturas

def listar_rupturas(resultado: dict, tabelas: dict, periodo: str, fornecedor=None, categoria=None,
                    classe=None) -> dict:
    data_ref = resultado["data_referencia"]
    cadastro = cadastro_com_classe(tabelas, data_ref)
    lista = juntar_cadastro(lista_do_periodo(resultado["por_sku"], periodo), cadastro)
    filtrada = filtrar(lista, fornecedor, categoria, classe)
    colunas = ["sku", "descricao", "categoria", "fornecedor", "classe", "dias_ruptura", "dias_sem_estimativa",
               "dias_em_campanha", "unidades_perdidas", "receita_perdida", "margem_perdida",
               "margem_unitaria_negativa"]
    return {"data_referencia": data_ref, "periodo": periodo, "totais": totalizar(lista),
            "totais_filtro": totalizar(filtrada), "itens": filtrada[colunas].to_dict("records"),
            "observacao": OBSERVACAO_RUPTURA}


def rupturas(sessao: Session, escopo: Escopo, periodo: str = "90d", **filtros) -> dict:
    tabelas, parametros = carregar_entradas(sessao, escopo)
    resultado = servico_rupturas.calcular_de_tabelas(tabelas, parametros)
    return listar_rupturas(resultado, tabelas, periodo, **filtros)


# ------------------------------------------------------------------ estoque parado

def _motivo_nao_avaliado(demanda) -> str:
    return "sem_demanda_conhecida" if pd.isna(demanda) else "demanda_zero"


def listar_estoque_parado(resultado: dict, tabelas: dict, fornecedor=None, categoria=None, classe=None,
                          motivo=None, decisao=None) -> dict:
    data_ref = resultado["data_referencia"]
    cadastro = cadastro_com_classe(tabelas, data_ref)
    detalhe = juntar_cadastro(resultado["detalhe"], cadastro)
    detalhe["decisao"] = detalhe["acao_status"]
    base = filtrar(detalhe, fornecedor, categoria, classe)

    parados = base[base["situacao"] == "parado"]
    if motivo is not None:
        parados = parados[parados["motivo"] == motivo]
    sem_filtro_de_decisao = parados
    if decisao == "para_decidir":
        parados = so_para_decidir(parados)
    elif decisao == "decididos":
        parados = parados[parados["decisao"] == "decidido"]
    nao = base[base["situacao"] == "nao_avaliado"]

    totais = resumir_detalhe(detalhe) | {"capital_estoque_total": resultado["totais"]["capital_estoque_total"]}
    filtro = resumir_detalhe(pd.concat([parados, nao]))
    # As quantidades de cada decisão ignoram o filtro de decisão, para as abas mostrarem os dois números.
    filtro["decisoes"] = resumir_detalhe(pd.concat([sem_filtro_de_decisao, nao]))["decisoes"]

    itens = [{
        "sku": r["sku"], "descricao": r["descricao"], "categoria": r["categoria"], "fornecedor": r["fornecedor"],
        "classe": r["classe"], "status_sku": r["status"], "motivo": r["motivo"], "cobertura_dias": r["cobertura_dias"],
        "estoque_atual": r["estoque_atual"], "capital": r["capital"], "excedente_unidades": r["excedente_unidades"],
        "excedente_valor": r["excedente_valor"], "custo_anual_manter": r["custo_anual_manter"],
        "acao_sugerida": r["acao_sugerida"], "custo_unitario": r["custo_unitario"], "preco_venda": r["preco_venda"],
        "preco_minimo": r["preco_minimo"], "abaixo_do_custo": bool(r["preco_minimo_abaixo_do_custo"]),
        "item_novo": bool(r["item_novo"]), "dias_sem_venda": r["dias_sem_venda"], "ultima_venda": r["ultima_venda"],
        "decisao": r["decisao"], "observacao_decisao": r["acao_observacao"]} for _, r in parados.iterrows()]
    nao_avaliados = [{
        "sku": r["sku"], "descricao": r["descricao"], "categoria": r["categoria"], "fornecedor": r["fornecedor"],
        "classe": r["classe"], "motivo": _motivo_nao_avaliado(r["demanda_diaria"]),
        "estoque_atual": r["estoque_atual"], "capital": r["capital"], "item_novo": bool(r["item_novo"])}
        for _, r in nao.iterrows()]
    return {"data_referencia": data_ref, "totais": totais, "totais_filtro": filtro, "itens": itens,
            "nao_avaliados": nao_avaliados}


def estoque_parado(sessao: Session, escopo: Escopo, **filtros) -> dict:
    tabelas, parametros = carregar_entradas(sessao, escopo)
    resultado = servico_parado.calcular_de_tabelas(tabelas, parametros, acoes_repo.listar_acoes(sessao, escopo.espaco_id))
    return listar_estoque_parado(resultado, tabelas, **filtros)


def conferir_sku(sessao: Session, escopo: Escopo, sku: str) -> None:
    """Aceita qualquer SKU do cadastro. 409 se não há dados; 404 se o SKU não existe."""
    if dados_repo.contar_skus(sessao, escopo.conjunto_id) == 0:
        raise DadosNaoCarregados()
    if not dados_repo.existe_sku(sessao, escopo.conjunto_id, sku):
        raise SkuNaoEncontrado(sku)


def salvar_decisao(sessao: Session, escopo: Escopo, sku: str, status: str, observacao: str) -> dict:
    """Grava no espaço de `escopo`. O SKU já foi conferido por `conferir_sku`."""
    try:
        acoes_repo.salvar_acao(sessao, escopo.espaco_id, sku, status, observacao)
        sessao.commit()
    except Exception:
        sessao.rollback()
        raise
    return {"sku": sku, "status": status, "observacao": observacao}
