"""Orçamento: escolhe quais sugestões cabem.

Prioridade = margem protegida / valor da compra. Escolhe-se sempre a de maior prioridade que
cabe no saldo (empate: ordem do código do SKU). A segunda compra de um SKU só concorre depois
que a primeira couber; se a primeira ficar de fora, as seguintes também ficam.
"""
import heapq

import pandas as pd

DENTRO = "dentro_do_orcamento"
FORA = "fora_do_orcamento"
MOTIVO_MARGEM = "margem negativa ou zero"
MOTIVO_SALDO = "não cabe no saldo restante do orçamento"
MOTIVO_DEPENDE = "depende da compra anterior do SKU, que ficou fora do orçamento"
TOLERANCIA = 1e-9


def aplicar_orcamento(sugestoes: pd.DataFrame, orcamento: float) -> pd.DataFrame:
    """Acrescenta situacao, motivo_orcamento e ordem_aprovacao. Pedidos em aberto não entram aqui."""
    s = sugestoes.copy().reset_index(drop=True)
    s["situacao"] = FORA
    s["motivo_orcamento"] = ""
    s["ordem_aprovacao"] = pd.array([pd.NA] * len(s), dtype="Int64")
    if s.empty:
        return s

    cadeias = {sku: g.sort_values("ordem_no_sku").index.tolist() for sku, g in s.groupby("sku")}
    posicao_na_cadeia = dict.fromkeys(cadeias, 0)
    fila = []

    def entrar(sku):
        i = cadeias[sku][posicao_na_cadeia[sku]]
        heapq.heappush(fila, (-s.at[i, "prioridade"], sku, i))

    for sku in cadeias:
        entrar(sku)

    saldo, aprovadas = float(orcamento), 0
    while fila:
        _, sku, i = heapq.heappop(fila)
        valor = s.at[i, "valor"]
        recusa = None
        if s.at[i, "margem_unitaria"] <= 0:
            recusa = MOTIVO_MARGEM
        elif valor > saldo + TOLERANCIA:
            recusa = MOTIVO_SALDO
        if recusa:
            s.at[i, "motivo_orcamento"] = recusa
            for j in cadeias[sku][posicao_na_cadeia[sku] + 1:]:  # o resto da cadeia depende desta
                s.at[j, "motivo_orcamento"] = MOTIVO_DEPENDE
            continue
        saldo -= valor
        aprovadas += 1
        s.at[i, "situacao"] = DENTRO
        s.at[i, "ordem_aprovacao"] = aprovadas
        if posicao_na_cadeia[sku] + 1 < len(cadeias[sku]):
            posicao_na_cadeia[sku] += 1
            entrar(sku)
    return s


def _agrupar(s: pd.DataFrame, chave) -> dict:
    saida = {}
    for nome, g in s.groupby(chave):
        dentro = g[g["situacao"] == DENTRO]
        saida[str(nome)] = {"sugestoes": int(len(g)), "necessidade": float(g["valor"].sum()),
                            "dentro": float(dentro["valor"].sum()),
                            "fora": float(g["valor"].sum() - dentro["valor"].sum()),
                            "margem_protegida": float(dentro["margem_protegida"].sum())}
    return saida


def resumir(s: pd.DataFrame, orcamento: float, pedidos_em_aberto: dict) -> dict:
    """Totais: necessidade, dentro, fora, saldo, margem protegida e em risco; por mês,
    fornecedor e classe; e quantos SKUs têm todas, parte ou nenhuma compra dentro do orçamento."""
    dentro = s[s["situacao"] == DENTRO]
    fora = s[s["situacao"] == FORA]
    por_sku = s.groupby("sku")["situacao"].agg(lambda x: (x == DENTRO).sum()), s.groupby("sku").size()
    aprovadas, total = por_sku
    return {
        "orcamento": float(orcamento),
        "necessidade_total": float(s["valor"].sum()),
        "dentro_do_orcamento": float(dentro["valor"].sum()),
        "fora_do_orcamento": float(fora["valor"].sum()),
        "saldo": float(orcamento - dentro["valor"].sum()),
        "margem_protegida": float(dentro["margem_protegida"].sum()),
        "margem_em_risco": float(fora["margem_protegida"].sum()),
        "sugestoes": int(len(s)), "sugestoes_dentro": int(len(dentro)), "sugestoes_fora": int(len(fora)),
        "skus_com_sugestao": int(len(total)),
        "skus_todas_aprovadas": int(((aprovadas == total) & (total > 0)).sum()),
        "skus_parte_aprovada": int(((aprovadas > 0) & (aprovadas < total)).sum()),
        "skus_nenhuma_aprovada": int((aprovadas == 0).sum()),
        "pedidos_em_aberto": pedidos_em_aberto,
        "por_mes": _agrupar(s.assign(mes=s["data_pedido"].dt.strftime("%Y-%m")), "mes") if len(s) else {},
        "por_fornecedor": _agrupar(s, "fornecedor") if len(s) else {},
        "por_classe": _agrupar(s, "classe") if len(s) else {},
    }
