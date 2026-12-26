"""As 9 ferramentas: descrição enviada ao modelo e execução. Guardam o estado da rodada em memória;
nada vai para o banco aqui."""
import re

import pandas as pd

from app.agente.contexto import Contexto, dia, num
from app.agente.regras import (ErroDeRegra, conferir_rascunho, contradicao_do_nivel, sem_acentos,
                               texto_sem_datas_de_estoque, texto_sem_numeros)
from app.agente.riscos import comparacao_de_cenarios, frase_do_nivel, frase_do_orcamento, nome_dos_niveis
from app.calculo.compras import GRUPO_AGORA, GRUPO_FORA, GRUPO_PROXIMAS

LIMITE_LISTA, LIMITE_MAXIMO, MAXIMO_SKUS = 20, 50, 10
GRUPOS = (GRUPO_AGORA, GRUPO_PROXIMAS, GRUPO_FORA)
# Como o modelo chama o cenário em uso. A API e o Simulador usam outro id, que sugere "por classe"
# mesmo quando os três níveis são iguais.
MANTER = "nivel_em_uso"
# A justificativa do nível fala das duas coisas. Conferência larga de propósito: só barra o que omite uma.
_FALA_DE_CAIXA = re.compile(r"caixa|capital|dinheiro|custo|invest")
_FALA_DE_FALTA = re.compile(r"falt|ruptura|perd")
CRITERIO_DO_SIMULADOR = ("maior ganho líquido estimado por ano em relação a noventa por cento para todos: margem "
                         "protegida a mais, menos o custo de manter o estoque extra")
COMO_TOMAR_POSICAO = ("Consulte os cenários com comparar_niveis_servico e, na resposta seguinte, chame "
                      f"recomendar_nivel com um deles ('{MANTER}' mantém o atual) e um porquê que fale do caixa "
                      "e do risco de faltar produto.")


def _f(nome: str, descricao: str, propriedades: dict | None = None, obrigatorias: list | None = None) -> dict:
    parametros = {"type": "object", "properties": propriedades or {}}
    if obrigatorias:
        parametros["required"] = obrigatorias
    return {"type": "function", "function": {"name": nome, "description": descricao, "parameters": parametros}}


_TEXTO = {"type": "string"}
_LIMITE = {"type": "integer", "description": f"Máximo de linhas (até {LIMITE_MAXIMO})."}
_LISTA = {"type": "array", "items": {"type": "string"}}
_RISCO = {"type": "object", "properties": {"id": _TEXTO, "codigo": _TEXTO}, "required": ["id", "codigo"]}

DESCRICOES = [
    _f("listar_compras", "Lista sugestões de compra.",
       {"grupo": {"type": "string", "enum": list(GRUPOS)}, "fornecedor": _TEXTO, "limite": _LIMITE}),
    _f("detalhar_skus", f"Demanda, prazo, estoque, ponto de pedido, fim do estoque, risco e sugestões de até "
       f"{MAXIMO_SKUS} SKUs.", {"skus": _LISTA}, ["skus"]),
    _f("ver_pedidos_em_aberto", "Pedidos já feitos e ainda não recebidos: atrasados, ou de itens parados.",
       {"filtro": {"type": "string", "enum": ["atrasados", "itens_parados"]}}, ["filtro"]),
    _f("listar_estoque_parado", "Itens parados com mais capital.", {"limite": _LIMITE}),
    _f("comparar_niveis_servico", "Cenários do simulador de nível de serviço. O cenário em_uso é o atual; "
       "indicado_pelo_simulador diz qual o Simulador recomenda, e por qual critério."),
    _f("criar_rascunho", "Cria o rascunho de um pedido para um fornecedor. Textos sem números. "
       "pedido_ao_fornecedor só pode ser 'antecipar_entrega' se algum dos ids tiver pode_antecipar_entrega "
       "verdadeiro; senão, 'nenhum'. A justificativa explica a decisão, sem datas e sem dizer quando o estoque acaba.",
       {"fornecedor": _TEXTO, "ids": _LISTA, "justificativa": _TEXTO,
        "riscos": {"type": "array", "description": "Os riscos a mostrar, escolhidos entre os de cada compra.",
                   "items": _RISCO},
        "pedido_ao_fornecedor": {"type": "string", "enum": ["nenhum", "antecipar_entrega"]}},
       ["fornecedor", "ids", "justificativa", "riscos", "pedido_ao_fornecedor"]),
    _f("segurar_sugestao", "Deixa uma sugestão fora dos pedidos, com o motivo (sem números).",
       {"id": _TEXTO, "motivo": _TEXTO}, ["id", "motivo"]),
    _f("recomendar_nivel", "Sua posição sobre o nível de serviço, obrigatória antes de concluir: outro cenário "
       f"do simulador, ou '{MANTER}' para manter o atual. Não muda os parâmetros. Só depois de ler o resultado de "
       "comparar_niveis_servico.",
       {"cenario": _TEXTO, "justificativa": _TEXTO}, ["cenario", "justificativa"]),
    _f("concluir", "Encerra a rodada com um resumo do que foi feito (sem números). Se algum rascunho tem risco, "
       "principal_risco é obrigatório: um dos que você usou. O app escreve a frase do risco e a do orçamento.",
       {"resumo": _TEXTO, "principal_risco": _RISCO}, ["resumo"]),
]


def _limite(valor) -> int:
    if valor is None:
        return LIMITE_LISTA
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 1:
        raise ErroDeRegra("'limite' deve ser um número inteiro maior que zero.")
    return min(valor, LIMITE_MAXIMO)


def _contar(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


class Ferramentas:
    def __init__(self, contexto: Contexto):
        self.c = contexto
        self.rascunhos: list[dict] = []
        self.seguradas: dict[str, str] = {}
        self.recomendacao: dict | None = None
        self.resumo: str | None = None
        self.frases_do_app: list[str] = []
        self._comparou = self._viu_cenarios = False
        self._contradicoes = 0
        self.codigos = set(contexto.cadastro["sku"]) | contexto.fornecedores

    def nova_resposta(self) -> None:
        """O modelo respondeu de novo: já leu o que foi devolvido até aqui."""
        self._viu_cenarios = self._comparou

    @property
    def faltam_de_agora(self) -> list[str]:
        return [i for i in self.c.agora_pendentes if i not in self.em_rascunho and i not in self.seguradas]

    @property
    def em_rascunho(self) -> set[str]:
        return {i for r in self.rascunhos for i in r["ids"]}

    def executar(self, nome: str, args: dict) -> tuple[dict, str]:
        """Devolve (resultado para o modelo, resumo do passo). Levanta ErroDeRegra."""
        funcao = getattr(self, f"_{nome}", None) if nome in {d["function"]["name"] for d in DESCRICOES} else None
        if funcao is None:
            raise ErroDeRegra(f"Ferramenta desconhecida: {nome}.")
        return funcao(args)

    def _texto_de_decisao(self, valor, campo: str) -> str:
        return texto_sem_datas_de_estoque(self._texto(valor, campo), campo)

    def _risco(self, pedido, ids: list) -> dict:
        """O risco que o agente escolheu, com o texto do código. Recusa o que não vale para a compra."""
        if not isinstance(pedido, dict):
            raise ErroDeRegra("Cada risco é um objeto com 'id' (da compra) e 'codigo'.")
        ident, codigo = pedido.get("id"), pedido.get("codigo")
        if ident not in ids:
            raise ErroDeRegra(f"{ident}: o risco precisa ser de uma compra deste pedido.")
        validos = {r["codigo"]: r["texto"] for r in self.c.itens[ident]["riscos"]}
        if codigo not in validos:
            raise ErroDeRegra(f"{ident}: o risco '{codigo}' não vale para esta compra. "
                              + (f"Valem: {', '.join(validos)}." if validos else "Ela não tem riscos."))
        return {"id": ident, "sku": self.c.itens[ident]["sku"], "codigo": codigo, "texto": validos[codigo]}

    def _texto(self, valor, campo: str) -> str:
        return texto_sem_numeros(valor, campo, self.codigos)

    def _listar_compras(self, a):
        grupo, fornecedor, limite = a.get("grupo"), a.get("fornecedor"), _limite(a.get("limite"))
        if grupo is not None and grupo not in GRUPOS:
            raise ErroDeRegra(f"'grupo' deve ser um destes: {', '.join(GRUPOS)}.")
        if fornecedor is not None and fornecedor not in self.c.fornecedores:
            raise ErroDeRegra("Fornecedor desconhecido.")
        ids = [i for i, x in self.c.itens.items()
               if (grupo is None or x["grupo"] == grupo) and (fornecedor is None or x["fornecedor"] == fornecedor)]
        saida = {"total": len(ids), "sugestoes": [self.c.item_para_modelo(i) for i in ids[:limite]]}
        return saida, f"{len(saida['sugestoes'])} de {len(ids)} sugestões listadas."

    def _detalhar_skus(self, a):
        skus = a.get("skus")
        if not isinstance(skus, list) or not 1 <= len(skus) <= MAXIMO_SKUS:
            raise ErroDeRegra(f"'skus' deve ser uma lista com um a {MAXIMO_SKUS} códigos.")
        desconhecidos = [s for s in skus if not isinstance(s, str) or s not in self.c.por_sku.index]
        if desconhecidos:
            raise ErroDeRegra(f"SKU desconhecido: {', '.join(map(str, desconhecidos))}.")
        saida = []
        for sku in skus:
            r = self.c.por_sku.loc[sku]
            ids = [i for i, x in self.c.itens.items() if x["sku"] == sku]
            primeira = self.c.itens[ids[0]] if ids else None
            aberto = self.c.abertos[self.c.abertos["sku"] == sku]
            saida.append({
                "sku": sku, "fornecedor": r["fornecedor"], "classe": r["classe"], "status": r["status"],
                "demanda_diaria": num(r["demanda_diaria"]), "desvio_demanda": num(r["desvio_demanda"]),
                "prazo_dias": num(r["lead_time"]), "desvio_prazo_dias": num(r["desvio_lead_time"]),
                "estoque_atual": num(self.c.estoque_atual.get(sku), 0), "unidades_em_aberto": int(aberto["quantidade"].sum()),
                "estoque_seguranca": num(r["estoque_seguranca"]), "ponto_pedido": num(r["ponto_pedido"]),
                "data_estoque_acaba": None if primeira is None else dia(primeira["data_estoque_acaba"]),
                "risco": {"pouco_historico": bool(r["pouco_historico"]),
                          "chega_depois_da_falta": any(self.c.itens[i]["chega_depois_da_falta"] for i in ids),
                          "alertas": sorted({al for i in ids for al in self.c.itens[i]["alertas"]})},
                "sugestoes": [self.c.item_para_modelo(i) for i in ids]})
        return {"skus": saida}, f"{_contar(len(saida), 'produto detalhado', 'produtos detalhados')}."

    def _ver_pedidos_em_aberto(self, a):
        filtro = a.get("filtro")
        if filtro not in ("atrasados", "itens_parados"):
            raise ErroDeRegra("'filtro' deve ser 'atrasados' ou 'itens_parados'.")
        detalhe = self.c.parado["detalhe"]
        parados = set(detalhe[detalhe["situacao"] == "parado"]["sku"])
        custo = self.c.tabelas["skus"].set_index("sku")["custo_unitario"]
        linhas = []
        for _, p in self.c.abertos.sort_values(["data_pedido", "sku"]).iterrows():
            chegada, atrasado = self.c.chegada_do_aberto(p), self.c.atrasado(p)
            if (atrasado if filtro == "atrasados" else p["sku"] in parados):
                linhas.append({"sku": p["sku"], "fornecedor": p["fornecedor"], "data_pedido": dia(p["data_pedido"]),
                               "chegada_prevista": dia(chegada), "quantidade_unidades": int(p["quantidade"]),
                               "valor": num(p["quantidade"] * custo[p["sku"]]),
                               "atrasado": atrasado, "sku_parado": p["sku"] in parados})
        return ({"total": len(linhas), "pedidos": linhas[:LIMITE_MAXIMO]}, f"{len(linhas)} pedidos em aberto.")

    def _listar_estoque_parado(self, a):
        d = self.c.parado["detalhe"]
        d = d[d["situacao"] == "parado"].sort_values(["capital", "sku"], ascending=[False, True])
        linhas = []
        for _, r in d.head(_limite(a.get("limite"))).iterrows():
            cad = self.c.cadastro.loc[r["sku"]]
            linhas.append({
                "sku": r["sku"], "fornecedor": cad["fornecedor"], "classe": cad["classe"], "motivo": r["motivo"],
                "estoque_atual": int(r["estoque_atual"]), "capital": num(r["capital"]),
                "excedente_valor": num(r["excedente_valor"]), "custo_anual_manter": num(r["custo_anual_manter"]),
                "cobertura_dias": num(r["cobertura_dias"]),
                "unidades_em_aberto": int(self.c.abertos[self.c.abertos["sku"] == r["sku"]]["quantidade"].sum())})
        return ({"total": int(len(d)), "itens": linhas},
                f"{_contar(len(linhas), 'produto parado listado', 'produtos parados listados')}.")

    def _cenarios_do_modelo(self) -> dict[str, dict]:
        """Os cenários como o modelo os conhece: o em uso como MANTER, e sem o uniforme igual a ele."""
        cenarios = self.c.simulacao()["cenarios"]
        em_uso = next(c for c in cenarios if c["em_uso"])
        return {MANTER if c["em_uso"] else c["id"]: c for c in cenarios
                if c["em_uso"] or c["niveis"] != em_uso["niveis"]}

    def _comparar_niveis_servico(self, a):
        do_modelo = self._cenarios_do_modelo()
        cenarios = [{
            "cenario": ident, "em_uso": c["em_uso"], "niveis": c["niveis"],
            **({"nome": nome_dos_niveis(c["niveis"])} if c["em_uso"] else {}),
            **{k: num(c["total"][k]) for k in ("capital", "custo_anual", "margem_perdida_90d", "ganho_liquido")},
            **{k: num(c["compras_90_dias"][k]) for k in ("necessidade_total", "dentro_do_orcamento",
                                                         "fora_do_orcamento")}}
            for ident, c in do_modelo.items()]
        self._comparou = True
        niveis = self._do_simulador()["niveis"]
        indicado = {"cenario": next(i for i, c in do_modelo.items() if c["niveis"] == niveis),
                    "criterio": CRITERIO_DO_SIMULADOR}
        return ({"cenarios": cenarios, "indicado_pelo_simulador": indicado},
                f"{len(cenarios)} cenários comparados.")

    def _do_simulador(self) -> dict:
        """O cenário que a tela do Simulador mostra como recomendado (mesma conta)."""
        simulacao = self.c.simulacao()
        ident = simulacao["maior_ganho_liquido"]["id"]
        return next(c for c in simulacao["cenarios"] if c["id"] == ident)

    def _criar_rascunho(self, a):
        fornecedor, ids, pedido = a.get("fornecedor"), a.get("ids"), a.get("pedido_ao_fornecedor", "nenhum")
        if not isinstance(fornecedor, str) or not isinstance(ids, list):
            raise ErroDeRegra("Informe 'fornecedor' (texto) e 'ids' (lista).")
        justificativa = self._texto_de_decisao(a.get("justificativa"), "justificativa")
        escolhidos = a.get("riscos") or []
        if not isinstance(escolhidos, list):
            raise ErroDeRegra("'riscos' deve ser uma lista.")
        conferir_rascunho(fornecedor, ids, pedido, self.c.itens, self.c.fornecedores, self.em_rascunho,
                          set(self.seguradas), self.c.ja_aprovadas)
        riscos = []
        for r in (self._risco(x, ids) for x in escolhidos):
            if r not in riscos:
                riscos.append(r)
        self.rascunhos.append({"fornecedor": fornecedor, "ids": list(ids), "justificativa": justificativa,
                               "riscos": riscos, "pedido_ao_fornecedor": pedido})
        return ({"ok": True, "itens": len(ids)},
                f"Rascunho para o Fornecedor {fornecedor} com {_contar(len(ids), 'compra', 'compras')}.")

    def _segurar_sugestao(self, a):
        ident = a.get("id")
        if not isinstance(ident, str) or ident not in self.c.itens:
            raise ErroDeRegra(f"{ident}: esse id não existe.")
        if ident in self.em_rascunho or ident in self.c.ja_aprovadas:
            raise ErroDeRegra(f"{ident}: já está em um rascunho; não pode ser segurada.")
        self.seguradas[ident] = self._texto_de_decisao(a.get("motivo"), "motivo")
        return {"ok": True}, f"{ident} segurada."

    def _recomendar_nivel(self, a):
        cenarios = self._cenarios_do_modelo()
        ident = a.get("cenario")
        if not isinstance(ident, str) or ident not in cenarios:
            raise ErroDeRegra(f"Cenário desconhecido. Use um destes: {', '.join(cenarios)}.")
        if not self._viu_cenarios:
            raise ErroDeRegra("Você ainda não leu os cenários. " + COMO_TOMAR_POSICAO)
        c, em_uso = cenarios[ident], cenarios[MANTER]["niveis"]
        manter = c["em_uso"]
        texto = a.get("justificativa")
        contradicao = isinstance(texto, str) and contradicao_do_nivel(
            texto, len(set(c["niveis"].values())) == 1, len(set(em_uso.values())) == 1, manter)
        if contradicao:
            self._contradicoes += 1
            if self._contradicoes == 1:
                raise ErroDeRegra(f"A justificativa contradiz a escolha: {contradicao}. Níveis em uso: "
                                  "veja o nome do cenário em uso. Reescreva.")
            justificativa = frase_do_nivel(em_uso, c)
        else:
            justificativa = self._texto(texto, "justificativa")
            falado = sem_acentos(justificativa)
            if not (_FALA_DE_CAIXA.search(falado) and _FALA_DE_FALTA.search(falado)):
                raise ErroDeRegra("A justificativa precisa falar das duas coisas: o caixa (dinheiro parado em "
                                  "estoque) e o risco de faltar produto.")
        do_simulador = self._do_simulador()
        indicado = do_simulador["niveis"]
        self.recomendacao = {"cenario": c["id"], "justificativa": justificativa, "niveis": c["niveis"],
                             "em_uso": manter, "niveis_em_uso": em_uso,
                             "justificativa_do_app": bool(contradicao),
                             # só quando difere: a tela e o script mostram, sem depender do texto da IA
                             "niveis_do_simulador": None if c["niveis"] == indicado else indicado,
                             "comparacao_com_o_simulador": [] if c["niveis"] == indicado else
                             comparacao_de_cenarios(c, do_simulador),
                             "total": {k: num(v) for k, v in c["total"].items()
                                                              if k != "diferenca_vs_em_uso" and k != "skus"},
                             "diferenca_vs_em_uso": {k: num(v) for k, v in c["total"]["diferenca_vs_em_uso"].items()},
                             "compras_90_dias": {k: num(v) for k, v in c["compras_90_dias"].items()}}
        passo = "Manter o atual." if manter else f"Cenário {ident} recomendado."
        return {"ok": True}, passo

    def _concluir(self, a):
        resumo = self._texto_de_decisao(a.get("resumo"), "resumo")
        problemas = []
        if faltam := self.faltam_de_agora:
            problemas.append("estas compras de agora precisam entrar em um rascunho ou ser seguradas com "
                             f"motivo: {', '.join(faltam)}.")
        if self.recomendacao is None:
            problemas.append("falta a sua posição sobre o nível de serviço. " + COMO_TOMAR_POSICAO)
        if problemas:
            raise ErroDeRegra("Ainda não dá para concluir: " + " Também: ".join(problemas))
        usados = [r for d in self.rascunhos for r in d["riscos"]]
        escolha = a.get("principal_risco")
        principal = None
        if usados:
            par = (escolha.get("id"), escolha.get("codigo")) if isinstance(escolha, dict) else None
            principal = next((r for r in usados if (r["id"], r["codigo"]) == par), None)
            if principal is None:
                raise ErroDeRegra("Informe 'principal_risco' com um dos riscos usados nos rascunhos: "
                                  + "; ".join(f"id {r['id']}, codigo {r['codigo']}" for r in usados) + ".")
        elif escolha:
            raise ErroDeRegra("Nenhum rascunho tem risco: conclua sem 'principal_risco'.")
        self.resumo = resumo
        self.frases_do_app = [
            f"Principal risco, na escolha do agente: {principal['sku']}. {principal['texto']}" if principal
            else "Nenhum risco foi apontado nos pedidos."]
        if aviso := frase_do_orcamento(self.c.fora_por_motivo()):
            self.frases_do_app.append(aviso)
        return {"ok": True}, "Rodada concluída."
