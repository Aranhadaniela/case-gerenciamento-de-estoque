"""Visão geral: junta capital, estoque parado, rupturas e compras. Recalculada a cada chamada."""
import pandas as pd
from sqlalchemy.orm import Session

from app.calculo.compras import GRUPO_AGORA, GRUPO_FORA, GRUPO_PROXIMAS
from app.calculo.estoque_parado import MOTIVOS, resumir_detalhe
from app.calculo.posicao import skus_no_ponto_de_pedido
from app.esquemas.parametros import Parametros
from app.repositorios import acoes_repo
from app.servicos import compras as servico_compras
from app.servicos import estoque_parado as servico_parado
from app.servicos import rupturas as servico_rupturas
from app.servicos.aprovadas import do_espaco as aprovadas_do_espaco
from app.servicos.entradas import Escopo, carregar_entradas
from app.servicos.listagens import (OBSERVACAO_COMPRAS, cadastro_com_classe, juntar_cadastro,
                                    so_para_decidir, sugestoes_enriquecidas)

OBSERVACAO_PONTO = (
    "Compara a posição atual (estoque mais pedidos em aberto) com o ponto de pedido fixo da etapa 2. Pode ser "
    "diferente da quantidade do grupo 'agora' em compras: lá o ponto de pedido do dia considera a previsão com "
    "campanhas e o orçamento pode deixar itens de fora.")


def _por_grupo(parados: pd.DataFrame, coluna: str) -> list[dict]:
    g = parados.groupby(coluna).agg(skus=("sku", "size"), capital=("capital", "sum")).reset_index()
    g = g.sort_values(["capital", coluna], ascending=[False, True])
    return [{"nome": r[coluna], "skus": int(r["skus"]), "capital": float(r["capital"])} for _, r in g.iterrows()]


def calcular_de_tabelas(tabelas: dict, parametros: Parametros, acoes: dict | None = None,
                        aprovadas: frozenset[str] = frozenset()) -> dict:
    rup = servico_rupturas.calcular_de_tabelas(tabelas, parametros)
    par = servico_parado.calcular_de_tabelas(tabelas, parametros, acoes)
    com = servico_compras.calcular_de_tabelas(tabelas, parametros)
    data_ref = com["data_referencia"]
    cadastro = cadastro_com_classe(tabelas, data_ref)

    # Capital em estoque, sem sobreposição: giro normal + cada motivo + não avaliado = total.
    tp = par["totais"]
    partes = [{"codigo": "giro_normal", "skus": 0, "capital": 0.0}]
    soma_skus, soma_capital = 0, 0.0
    for m in MOTIVOS:
        x = tp["por_motivo"][m]
        partes.append({"codigo": m, "skus": x["skus"], "capital": x["capital"]})
        soma_skus += x["skus"]
        soma_capital += x["capital"]
    partes.append({"codigo": "nao_avaliado", "skus": tp["nao_avaliados"]["skus"], "capital": tp["nao_avaliados"]["capital"]})
    soma_skus += tp["nao_avaliados"]["skus"]
    soma_capital += tp["nao_avaliados"]["capital"]
    partes[0] = {"codigo": "giro_normal", "skus": tp["skus_com_estoque"] - soma_skus,
                 "capital": tp["capital_estoque_total"] - soma_capital}

    detalhe = juntar_cadastro(par["detalhe"], cadastro)
    parados = detalhe[detalhe["situacao"] == "parado"]
    decididos = int((parados["acao_status"] == "decidido").sum())
    estoque_parado = {
        "skus_parados": tp["skus_parados"], "capital_parado": tp["capital_dos_skus_parados"],
        "capital_para_decidir": resumir_detalhe(so_para_decidir(parados))["capital_dos_skus_parados"],
        "excedente_valor": tp["excedente_total"], "custo_anual_manter": tp["custo_anual_manter"],
        "decididos": decididos, "para_decidir": tp["skus_parados"] - decididos,
        "por_motivo": [{"motivo": m, "skus": tp["por_motivo"][m]["skus"], "capital": tp["por_motivo"][m]["capital"],
                        "custo_anual_manter": tp["por_motivo"][m]["custo_anual_manter"]} for m in MOTIVOS],
        "por_categoria": _por_grupo(parados, "categoria"), "por_fornecedor": _por_grupo(parados, "fornecedor")}

    def ruptura(periodo_sufixo, chave):
        t = rup["totais"][chave]
        p = rup["por_sku"]
        return {"skus": int((p[f"dias_ruptura{periodo_sufixo}"] > 0).sum()), "dias_ruptura": t["dias_ruptura"],
                "dias_sem_estimativa": t["dias_sem_estimativa"], "unidades_perdidas": t["unidades_perdidas"],
                "receita_perdida": t["receita_perdida"], "margem_perdida": t["margem_perdida"]}

    s = sugestoes_enriquecidas(com, cadastro, aprovadas)
    do_primeiro_dia = s[s["grupo"] == GRUPO_AGORA]
    agora = do_primeiro_dia[~do_primeiro_dia["ja_aprovada"]]  # o que ainda falta fazer
    proximas = s[s["grupo"] == GRUPO_PROXIMAS]
    fora = s[s["grupo"] == GRUPO_FORA]
    t = com["totais"]
    compras = {
        "orcamento": t["orcamento"], "valor_usado": t["dentro_do_orcamento"], "saldo": t["saldo"],
        "necessidade_total": t["necessidade_total"],
        "agora": {"sugestoes": int(len(agora)), "unidades": int(agora["quantidade_unidades"].sum()),
                  "valor": float(agora["valor"].sum()),
                  "data_limite": agora["data_pedido"].min() if len(agora) else None,
                  "chegam_depois_da_falta": int(agora["chega_depois_da_falta"].sum()),
                  "ja_aprovadas": int(do_primeiro_dia["ja_aprovada"].sum())},
        "proximas_sugestoes": int(len(proximas)), "proximas_valor": float(proximas["valor"].sum()),
        "fora_sugestoes": int(len(fora)), "fora_valor": float(fora["valor"].sum()),
        "observacao": OBSERVACAO_COMPRAS}

    base = com["parametros_sku"]
    atual = tabelas["estoque"]
    atual = atual[atual["data"] == data_ref].set_index("sku")["estoque_disponivel"]
    abertos = tabelas["compras"][tabelas["compras"]["data_recebimento"].isna()]
    no_ponto = skus_no_ponto_de_pedido(base, atual, abertos)
    sem_leitura = int((~tabelas["skus"]["sku"].isin(atual.index)).sum())  # fora do capital: não é zero
    return {
        "data_referencia": data_ref, "skus": int(len(tabelas["skus"])),
        "capital_em_estoque": {"total": tp["capital_estoque_total"], "partes": partes,
                               "itens_novos": tp["item_novo_com_estoque"], "skus_sem_leitura": sem_leitura},
        "estoque_parado": estoque_parado,
        "ruptura": {"ultimos_90_dias": ruptura("_90d", "ultimos_90_dias"), "historico": ruptura("", "historico"),
                    "observacao": rup["totais"]["observacao"]},
        "compras": compras,
        "skus_no_ponto_de_pedido": {"quantidade": int(len(no_ponto)), "observacao": OBSERVACAO_PONTO},
    }


def calcular(sessao: Session, escopo: Escopo) -> dict:
    tabelas, parametros = carregar_entradas(sessao, escopo)
    return calcular_de_tabelas(tabelas, parametros, acoes_repo.listar_acoes(sessao, escopo.espaco_id),
                               aprovadas_do_espaco(sessao, escopo, tabelas, parametros).ids)
