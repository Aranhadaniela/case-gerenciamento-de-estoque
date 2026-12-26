"""Detalhe de um SKU: o passo a passo do cálculo, a situação do estoque, as sugestões e a série diária."""
import math

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.calculo import constantes as k
from app.calculo.abc import classificar_abc
from app.calculo.demanda import intervalos_de_campanha, montar_grade
from app.calculo.estoque_parado import classificar_estoque_parado
from app.calculo.lead_time import lead_times_recebidos
from app.dados.limpeza import data_de_referencia
from app.esquemas.parametros import Parametros
from app.repositorios import acoes_repo, dados_repo
from app.servicos import compras as servico_compras
from app.servicos.aprovadas import do_espaco as aprovadas_do_espaco
from app.servicos.entradas import Escopo, carregar_entradas, preparar
from app.servicos.excecoes import DadosNaoCarregados, SkuNaoEncontrado
from app.servicos.listagens import (OBSERVACAO_COMPRAS, cadastro_com_classe, registro_da_sugestao,
                                    sugestoes_enriquecidas)

OBSERVACAO = ("O passo a passo mostra cada valor usado no cálculo da etapa 2 (demanda, lead time, estoque de "
              "segurança e ponto de pedido) e a conta da quantidade sugerida até o arredondamento. " + OBSERVACAO_COMPRAS)
LIMITE_LEAD_TIMES = 200


def _n(x):
    """NaN -> None (os esquemas também limpam, mas aqui facilita as contas)."""
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else x


def _abc(sku, tabelas, data_ref):
    abc = classificar_abc(list(tabelas["skus"]["sku"]), tabelas["vendas"], data_ref).set_index("sku")
    return {"janela_inicio": data_ref - pd.Timedelta(days=k.JANELA_ABC_DIAS - 1), "janela_fim": data_ref,
            "dias_janela": k.JANELA_ABC_DIAS, "receita_do_sku": abc.loc[sku, "receita_180d"],
            "receita_total": abc["receita_180d"].sum(),
            "fracao_acumulada_antes": abc.loc[sku, "fracao_acumulada_antes"],
            "corte_a": k.CORTE_ABC_A, "corte_b": k.CORTE_ABC_B, "classe": abc.loc[sku, "classe"]}


def _demanda(sku, r, janela: pd.DataFrame, campanhas) -> dict:
    sem = janela["sem_leitura"]
    ajust = janela["ajustado"] & ~sem
    rup = janela["ruptura"] & ~sem & ~ajust
    camp = janela["campanha"] & ~(sem | ajust | rup)
    inicio, fim = janela["data"].min(), janela["data"].max()
    validos = janela[janela["valido"]]["unidades_vendidas"]
    return {
        "janela_inicio": inicio, "janela_fim": fim, "dias_na_janela": int(len(janela)),
        "dias_validos": int(r["dias_validos"]),
        "dias_excluidos": {"sem_leitura": int(sem.sum()), "ajustado": int(ajust.sum()),
                           "ruptura": int(rup.sum()), "campanha": int(camp.sum())},
        "campanhas_na_janela": [{"inicio": a, "fim": b} for a, b in intervalos_de_campanha(campanhas)
                                if b >= inicio and a <= fim],
        "unidades_nos_dias_validos": float(validos.sum()) if len(validos) else None,
        "demanda_diaria": r["demanda_diaria"], "desvio_demanda": r["desvio_demanda"],
        "minimo_dias_validos": k.MIN_DIAS_VALIDOS_DEMANDA, "pouco_historico": bool(r["pouco_historico"]),
        "sem_dados_demanda": bool(r["sem_dados_demanda"])}


def _lead_time(sku, r, compras: pd.DataFrame) -> dict:
    valores = None
    if r["fonte_lead_time"] == "sku":
        recebidas = lead_times_recebidos(compras)
        valores = [int(v) for v in recebidas[recebidas["sku"] == sku]["lead_time"]][:LIMITE_LEAD_TIMES]
    return {"fonte": r["fonte_lead_time"], "pedidos_sku": int(r["pedidos_sku"]),
            "pedidos_fornecedor": int(r["pedidos_fornecedor"]), "minimo_pedidos_sku": k.MIN_PEDIDOS_LEAD_TIME_SKU,
            "lead_times_do_sku_dias": valores, "lead_time": r["lead_time"], "desvio_lead_time": r["desvio_lead_time"]}


def _estoque_seguranca(r) -> dict:
    d, sd, L, sL = (_n(float(r[c])) for c in ("demanda_diaria", "desvio_demanda", "lead_time", "desvio_lead_time"))
    completo = None not in (d, sd, L, sL)
    return {"nivel_servico": r["nivel_servico"], "z": r["z"], "demanda_diaria": d, "desvio_demanda": sd,
            "lead_time": L, "desvio_lead_time": sL,
            "parte_demanda": L * sd ** 2 if completo else None, "parte_lead_time": d ** 2 * sL ** 2 if completo else None,
            "estoque_seguranca": r["estoque_seguranca"]}


def _ponto(r) -> dict:
    ponto = _n(float(r["ponto_pedido"]))
    porque = "descontinuado" if r["status"] == "descontinuado" else ("sem_dados" if ponto is None else None)
    return {"demanda_diaria": r["demanda_diaria"], "lead_time": r["lead_time"],
            "estoque_seguranca": r["estoque_seguranca"], "ponto_pedido": ponto, "sem_ponto_porque": porque}


def _situacao_estoque(sku, r, tabelas, parametros, com, data_ref, acoes) -> dict:
    cad = tabelas["skus"].set_index("sku").loc[sku]
    est = tabelas["estoque"]
    leitura = est[(est["sku"] == sku) & (est["data"] == data_ref)]["estoque_disponivel"]
    atual = int(leitura.iloc[0]) if len(leitura) else None
    abertos = tabelas["compras"][tabelas["compras"]["data_recebimento"].isna() & (tabelas["compras"]["sku"] == sku)]
    lead = _n(float(r["lead_time"]))
    pedidos = []
    for _, a in abertos.iterrows():
        chegada = None if lead is None else a["data_pedido"] + pd.Timedelta(days=math.ceil(lead))
        pedidos.append({"po_id": a["po_id"], "quantidade": int(a["quantidade"]), "data_pedido": a["data_pedido"],
                        "chegada_prevista": chegada, "atrasado": chegada is not None and chegada <= data_ref})
    em_aberto = int(abertos["quantidade"].sum())
    posicao = None if atual is None else float(atual + em_aberto)
    ponto = _n(float(r["ponto_pedido"]))
    demanda = _n(float(r["demanda_diaria"]))
    vendas = tabelas["vendas"]
    ultima = vendas[(vendas["sku"] == sku) & (vendas["unidades_vendidas"] > 0)]["data"].max()
    ultima = None if pd.isna(ultima) else ultima

    detalhe, _ = classificar_estoque_parado(
        tabelas["skus"], tabelas["estoque"], tabelas["vendas"], com["parametros_sku"][["sku", "demanda_diaria"]],
        data_ref, parametros.limite_cobertura_dias, parametros.desconto_maximo, parametros.custo_capital_ano,
        parametros.custo_armazenagem_mes)
    linha = detalhe[detalhe["sku"] == sku]
    if len(linha):
        situacao = linha.iloc[0]["situacao"]
        motivo = linha.iloc[0]["motivo"] if situacao == "parado" else None
    else:
        situacao, motivo = ("giro_normal" if (atual or 0) > 0 else "sem_estoque"), None
    acao = acoes.get(sku) if situacao == "parado" else None
    return {
        "estoque_atual": atual, "capital": (atual or 0) * float(cad["custo_unitario"]),
        "unidades_em_aberto": em_aberto, "pedidos_em_aberto": pedidos, "posicao": posicao, "ponto_pedido": ponto,
        "no_ponto_de_pedido": (posicao <= ponto + 1e-9) if (posicao is not None and ponto is not None
                                                            and cad["status"] == "ativo") else None,
        "cobertura_dias": (atual / demanda) if (atual is not None and demanda and demanda > 0) else None,
        "dias_sem_venda": None if ultima is None else int((data_ref - ultima).days), "ultima_venda": ultima,
        "situacao": situacao, "motivo_parado": motivo,
        "decisao": None if situacao != "parado" else (acao.status if acao else "pendente"),
        "observacao_decisao": None if situacao != "parado" else (acao.observacao if acao else "")}


def _serie(sku, tabelas, campanhas, data_ref, periodo) -> list[dict]:
    if periodo == "90d":
        inicio = data_ref - pd.Timedelta(days=k.JANELA_DEMANDA_DIAS - 1)
    else:
        inicio = min(tabelas["estoque"]["data"].min(), tabelas["vendas"]["data"].min())
    g = montar_grade([sku], tabelas["vendas"], tabelas["estoque"], campanhas, inicio, data_ref)
    return [{"data": r["data"], "estoque": r["estoque_disponivel"], "origem": r["origem"],
             "unidades_vendidas": int(r["unidades_vendidas"]), "ruptura": bool(r["ruptura"]),
             "campanha": bool(r["campanha"])} for _, r in g.iterrows()]


def calcular_de_tabelas(tabelas: dict, parametros: Parametros, sku: str, periodo: str = "90d",
                        acoes: dict | None = None, aprovadas: frozenset[str] = frozenset()) -> dict:
    cad = tabelas["skus"].set_index("sku")
    if sku not in cad.index:
        raise SkuNaoEncontrado(sku)
    acoes = acoes or {}
    data_ref, campanhas = preparar(tabelas, parametros)
    com = servico_compras.calcular_de_tabelas(tabelas, parametros)
    r = com["parametros_sku"].set_index("sku").loc[sku]
    janela = montar_grade([sku], tabelas["vendas"], tabelas["estoque"], campanhas,
                          data_ref - pd.Timedelta(days=k.JANELA_DEMANDA_DIAS - 1), data_ref)

    cadastro = cadastro_com_classe(tabelas, data_ref)
    s = sugestoes_enriquecidas(com, cadastro, aprovadas)
    s = s[s["sku"] == sku].sort_values("ordem_no_sku")
    sugestoes = []
    for _, linha in s.iterrows():
        d = registro_da_sugestao(linha, parametros.periodo_revisao_dias)
        d["conta"] = {
            "posicao": linha["posicao"], "ponto_pedido_do_dia": linha["ponto_pedido_dia"],
            "lead_time_dias": int(linha["lead_dias"]), "revisao_dias": parametros.periodo_revisao_dias,
            "demanda_lead_time": linha["demanda_lead_time"],
            "demanda_lead_time_mais_revisao": linha["demanda_lead_time_revisao"],
            "estoque_seguranca": linha["estoque_seguranca"],
            "quantidade_antes_do_arredondamento": linha["falta_antes_arredondar"],
            "lote": int(linha["lote"]), "pedido_minimo": int(linha["moq"]), "unidade_compra": linha["unidade_compra"],
            "quantidade_depois_do_arredondamento": int(linha["quantidade_unidades"])}
        sugestoes.append(d)

    c = cad.loc[sku]
    return {
        "data_referencia": data_ref,
        "cadastro": {"sku": sku, "descricao": c["descricao"], "marca": c["marca"], "categoria": c["categoria"],
                     "status": c["status"], "fornecedor": c["fornecedor"], "custo_unitario": c["custo_unitario"],
                     "preco_venda": c["preco_venda"], "unidade_compra": c["unidade_compra"], "moq": int(c["moq"])},
        "calculo": {"abc": _abc(sku, tabelas, data_ref), "demanda": _demanda(sku, r, janela, campanhas),
                    "lead_time": _lead_time(sku, r, tabelas["compras"]), "estoque_seguranca": _estoque_seguranca(r),
                    "ponto_pedido": _ponto(r)},
        "situacao_estoque": _situacao_estoque(sku, r, tabelas, parametros, com, data_ref, acoes),
        "sugestoes_compra": sugestoes, "periodo_serie": periodo,
        "serie_diaria": _serie(sku, tabelas, campanhas, data_ref, periodo), "observacao": OBSERVACAO}


def calcular(sessao: Session, escopo: Escopo, sku: str, periodo: str = "90d") -> dict:
    tabelas, parametros = carregar_entradas(sessao, escopo)
    return calcular_de_tabelas(tabelas, parametros, sku, periodo, acoes_repo.listar_acoes(sessao, escopo.espaco_id),
                               aprovadas_do_espaco(sessao, escopo, tabelas, parametros).ids)


def listar_skus(sessao: Session, escopo: Escopo) -> list[dict]:
    """Lista curta para a busca do frontend. Só precisa dos dados (não dos parâmetros)."""
    tabelas = dados_repo.ler_tabelas(sessao, escopo.conjunto_id)
    if tabelas["skus"].empty:
        raise DadosNaoCarregados()
    data_ref = data_de_referencia(tabelas["vendas"], tabelas["estoque"])
    cad = cadastro_com_classe(tabelas, data_ref)
    return cad.sort_values("sku")[["sku", "descricao", "marca", "categoria", "fornecedor", "status", "classe"]].to_dict("records")
