"""Tudo o que o agente enxerga, calculado uma vez por rodada com os serviços que já existem.

O QUE SAI DA MÁQUINA é montado só aqui e em ferramentas.py, campo a campo (lista do que PODE ir):
códigos de SKU e de fornecedor, classe, datas, números e códigos fixos do próprio app. Marca,
descrição, categoria, nome de fornecedor, nome de campanha, número do pedido de compra (po_id) e
observações digitadas nunca entram."""
import math
from collections import Counter

import pandas as pd

from app.agente.riscos import riscos_da_compra
from app.calculo.antecipacao import antecipar_compra
from app.calculo.compras import GRUPO_AGORA, GRUPO_FORA, GRUPO_PROXIMAS
from app.calculo.simulador import custo_anual_de_manter
from app.esquemas.parametros import Parametros
from app.servicos import compras as servico_compras
from app.servicos import estoque_parado as servico_parado
from app.servicos import simulador as servico_simulador
from app.servicos.listagens import CODIGO_MOTIVO_ORCAMENTO, cadastro_com_classe, sugestoes_enriquecidas

PROXIMAS_NO_RESUMO = 30


def num(x, casas: int = 2):
    """Número do Python, arredondado; vazio vira None."""
    if x is None or pd.isna(x) or math.isinf(float(x)):
        return None
    return round(float(x), casas)


def dia(x) -> str | None:
    return None if x is None or pd.isna(x) else f"{pd.Timestamp(x):%Y-%m-%d}"


class Contexto:
    def __init__(self, tabelas: dict, parametros: Parametros, acoes: dict | None = None,
                 ja_aprovadas: set[str] = frozenset()):
        self.tabelas, self.parametros = tabelas, parametros
        self.resultado = servico_compras.calcular_de_tabelas(tabelas, parametros)
        self.data_ref = self.resultado["data_referencia"]
        self.primeiro_dia = self.data_ref + pd.Timedelta(days=1)
        self.ultimo_dia_antecipavel = self.primeiro_dia + pd.Timedelta(days=parametros.periodo_revisao_dias - 1)
        self.cadastro = cadastro_com_classe(tabelas, self.data_ref).set_index("sku", drop=False)
        self.parado = servico_parado.calcular_de_tabelas(tabelas, parametros, acoes)
        self.por_sku = self.resultado["parametros_sku"].set_index("sku", drop=False)
        estoque = tabelas["estoque"]
        self.estoque_atual = estoque[estoque["data"] == self.data_ref].set_index("sku")["estoque_disponivel"]
        compras = tabelas["compras"]
        self.abertos = compras[compras["data_recebimento"].isna()]
        self.fornecedores = set(tabelas["fornecedores"]["fornecedor"])
        self.fornecedores_com_atraso = {p["fornecedor"] for _, p in self.abertos.iterrows()
                                        if self.atrasado(p)}
        self.itens = self._itens()
        self.ja_aprovadas = set(ja_aprovadas) & set(self.itens)
        self._simulacao = None

    def chegada_do_aberto(self, pedido) -> pd.Timestamp | None:
        """Quando um pedido já feito deveria chegar (data do pedido mais o prazo médio)."""
        sku = pedido["sku"]
        prazo = num(self.por_sku.loc[sku]["lead_time"]) if sku in self.por_sku.index else None
        return None if prazo is None else pedido["data_pedido"] + pd.Timedelta(days=math.ceil(prazo))

    def atrasado(self, pedido) -> bool:
        chegada = self.chegada_do_aberto(pedido)
        return chegada is not None and chegada <= self.data_ref

    def _itens(self) -> dict[str, dict]:
        """Uma sugestão por id estável: SKU#ordem."""
        itens = {}
        s = sugestoes_enriquecidas(self.resultado, self.cadastro.reset_index(drop=True))
        for _, r in s.sort_values(["data_pedido", "sku", "ordem_no_sku"]).iterrows():
            ident = f"{r['sku']}#{int(r['ordem_no_sku'])}"
            pode = r["grupo"] == GRUPO_AGORA or (r["grupo"] == GRUPO_PROXIMAS
                                                 and r["data_pedido"] <= self.ultimo_dia_antecipavel)
            antecipacao = None
            if pode:
                antecipacao = antecipar_compra(
                    r["data_pedido"], self.primeiro_dia, int(r["lead_dias"]), float(r["valor"]),
                    self.parametros.custo_capital_ano, self.parametros.custo_armazenagem_mes,
                    r["data_estoque_acaba"])
            itens[ident] = {
                "id": ident, "sku": r["sku"], "ordem": int(r["ordem_no_sku"]), "fornecedor": r["fornecedor"],
                "classe": r["classe"], "grupo": r["grupo"], "data_limite": r["data_pedido"],
                "chegada_prevista": r["chegada_prevista"], "lead_dias": int(r["lead_dias"]),
                "quantidade_unidades": int(r["quantidade_unidades"]),
                "caixas": int(r["quantidade_unidade_compra"]) if r["caixa"] else None,
                "valor": float(r["valor"]), "margem_protegida": float(r["margem_protegida"]),
                "data_estoque_acaba": None if pd.isna(r["data_estoque_acaba"]) else r["data_estoque_acaba"],
                "chega_depois_da_falta": bool(r["chega_depois_da_falta"]), "alertas": list(r["alertas"]),
                "motivo_orcamento": CODIGO_MOTIVO_ORCAMENTO.get(r["motivo_orcamento"]),  # só a contagem vai ao modelo
                "antecipacao": antecipacao}
            sku = self.por_sku.loc[r["sku"]]
            itens[ident]["riscos"] = [] if antecipacao is None else riscos_da_compra(
                itens[ident], num(sku["lead_time"]), num(sku["desvio_lead_time"]),
                r["fornecedor"] in self.fornecedores_com_atraso)
        return itens

    @property
    def agora_pendentes(self) -> list[str]:
        return [i for i, x in self.itens.items() if x["grupo"] == GRUPO_AGORA and i not in self.ja_aprovadas]

    def copia_para_rascunho(self, ident: str) -> dict:
        """Os números do item como entram no pedido de agora (chegada recalculada se antecipado)."""
        x = self.itens[ident]
        a = x["antecipacao"]
        sku = self.cadastro.loc[x["sku"]]
        return {
            "id": ident, "sku": x["sku"], "ordem": x["ordem"], "classe": x["classe"], "grupo": x["grupo"],
            "quantidade_unidades": x["quantidade_unidades"], "caixas": x["caixas"], "valor": num(x["valor"], 4),
            "margem_protegida": num(x["margem_protegida"], 4), "data_pedido": dia(a["nova_data"]),
            "chegada_prevista": dia(a["nova_chegada"]), "data_original": dia(a["data_original"]),
            "chegada_original": dia(x["chegada_prevista"]), "dias_antecipados": a["dias_antecipados"],
            "custo_antecipacao": num(a["custo_antecipacao"], 6), "data_estoque_acaba": dia(x["data_estoque_acaba"]),
            "chega_depois_da_falta": a["chega_depois_da_falta"],
            # Só para a mensagem do pedido e a tela; nunca vão para o modelo.
            "descricao": str(sku["descricao"]), "marca": str(sku["marca"])}

    def copia_para_segurada(self, ident: str) -> dict:
        """Os números (do código) de uma sugestão segurada."""
        x = self.itens[ident]
        return {"id": ident, "sku": x["sku"], "fornecedor": x["fornecedor"], "classe": x["classe"],
                "grupo": x["grupo"], "quantidade_unidades": x["quantidade_unidades"], "valor": num(x["valor"], 4),
                "data_limite": dia(x["data_limite"]), "data_estoque_acaba": dia(x["data_estoque_acaba"])}

    def item_para_modelo(self, ident: str) -> dict:
        x = self.itens[ident]
        a = x["antecipacao"]
        saida = {
            "id": ident, "sku": x["sku"], "fornecedor": x["fornecedor"], "classe": x["classe"], "grupo": x["grupo"],
            "data_limite": dia(x["data_limite"]), "chegada_prevista": dia(x["chegada_prevista"]),
            "quantidade_unidades": x["quantidade_unidades"], "valor": num(x["valor"]),
            "margem_protegida": num(x["margem_protegida"]), "data_estoque_acaba": dia(x["data_estoque_acaba"]),
            "chega_depois_da_falta": x["chega_depois_da_falta"], "alertas": x["alertas"],
            "pode_entrar_no_pedido": a is not None}
        if a is not None:
            saida["riscos"] = x["riscos"]
            saida["pode_antecipar_entrega"] = a["chega_depois_da_falta"]
        if ident in self.ja_aprovadas:
            saida["ja_aprovada"] = True
        if a is not None and a["dias_antecipados"]:
            saida["se_antecipar"] = {
                "data_original": dia(a["data_original"]), "nova_data": dia(a["nova_data"]),
                "dias_antecipados": a["dias_antecipados"], "nova_chegada": dia(a["nova_chegada"]),
                "custo_antecipacao": num(a["custo_antecipacao"]),
                "chega_depois_da_falta": a["chega_depois_da_falta"]}
        return saida

    def simulacao(self) -> dict:
        if self._simulacao is None:
            bruto = servico_simulador.simular_de_tabelas(self.tabelas, self.parametros)
            self._simulacao = servico_simulador.para_api(bruto, self.parametros)
        return self._simulacao

    def fora_por_motivo(self) -> dict[str, int]:
        motivos = Counter(x["motivo_orcamento"] for i, x in self.itens.items()
                          if x["grupo"] == GRUPO_FORA and i not in self.ja_aprovadas)
        return {m: motivos[m] for m in CODIGO_MOTIVO_ORCAMENTO.values()}

    def resumo(self) -> dict:
        """A primeira mensagem: a situação, as compras "agora" e as próximas mais urgentes dos
        mesmos fornecedores."""
        p = self.parametros
        totais = self.resultado["totais"]
        agora = self.agora_pendentes
        dos_mesmos = {self.itens[i]["fornecedor"] for i in agora}
        proximas = [i for i, x in self.itens.items()
                    if x["grupo"] == GRUPO_PROXIMAS and x["antecipacao"] is not None
                    and x["fornecedor"] in dos_mesmos and i not in self.ja_aprovadas]
        por_fornecedor = {}
        for i, x in self.itens.items():
            f = por_fornecedor.setdefault(x["fornecedor"], {
                "agora": 0, "proximas_que_podem_entrar": 0, "outras_proximas": 0, "fora_do_orcamento": 0})
            if i in self.ja_aprovadas:
                continue
            if x["grupo"] == GRUPO_AGORA:
                f["agora"] += 1
            elif x["grupo"] == GRUPO_FORA:
                f["fora_do_orcamento"] += 1
            else:
                f["proximas_que_podem_entrar" if x["antecipacao"] else "outras_proximas"] += 1
        parados = self.parado["detalhe"][self.parado["detalhe"]["situacao"] == "parado"]
        aberto = totais["pedidos_em_aberto"]
        return {
            "data_referencia": dia(self.data_ref), "data_do_pedido": dia(self.primeiro_dia),
            "ultima_data_limite_que_pode_antecipar": dia(self.ultimo_dia_antecipavel),
            "periodo_revisao_dias": p.periodo_revisao_dias,
            "custo_anual_de_manter_estoque": num(custo_anual_de_manter(1.0, p.custo_capital_ano,
                                                                       p.custo_armazenagem_mes), 4),
            "orcamento_90_dias": {
                "total": num(totais["orcamento"]), "dentro": num(totais["dentro_do_orcamento"]),
                "saldo": num(totais["saldo"]), "fora": num(totais["fora_do_orcamento"]),
                "margem_em_risco": num(totais["margem_em_risco"]),
                "compras_fora_por_motivo": self.fora_por_motivo()},
            "sugestoes_por_fornecedor": por_fornecedor,
            "compras_agora": [self.item_para_modelo(i) for i in agora],
            "proximas_mais_urgentes": [self.item_para_modelo(i) for i in proximas[:PROXIMAS_NO_RESUMO]],
            "proximas_omitidas": max(len(proximas) - PROXIMAS_NO_RESUMO, 0),
            # A lista acima é só de quem tem compra agora (antecipar serve para juntar pedidos).
            "proximas_mais_urgentes_sao_de": sorted(dos_mesmos),
            "proximas_de_fornecedores_sem_compra_agora": {
                f: n["proximas_que_podem_entrar"] for f, n in sorted(por_fornecedor.items())
                if f not in dos_mesmos and n["proximas_que_podem_entrar"]},
            "ja_aprovadas": sorted(self.ja_aprovadas),
            "estoque_parado": {"skus": int(len(parados)), "capital": num(parados["capital"].sum()),
                               "excedente": num(parados["excedente_valor"].sum())},
            "pedidos_em_aberto": {"pedidos": aberto["pedidos"], "atrasados": aberto["atrasados"],
                                  "valor": num(aberto["valor"])},
            "skus_nao_avaliados": int(len(self.resultado["nao_avaliados"]))}
