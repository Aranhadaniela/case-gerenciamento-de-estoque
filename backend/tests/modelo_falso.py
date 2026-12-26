"""Modelo falso: responde pelo httpx.MockTransport, então o cliente de verdade é exercitado sem rede."""
import json

import httpx

from app.agente.cliente import ClienteIA

CHAVE = "chave-secreta-de-teste"


def chamada(nome: str, _id: str | None = None, **args) -> dict:
    return {"id": _id or f"call_{nome}", "type": "function",
            "function": {"name": nome, "arguments": json.dumps(args, ensure_ascii=False)}}


def rascunho(fornecedor: str, ids: list, **troca) -> dict:
    args = {"fornecedor": fornecedor, "ids": ids, "justificativa": "Compra necessária agora.",
            "riscos": ["Atraso do fornecedor."], "pedido_ao_fornecedor": "nenhum"} | troca
    return chamada("criar_rascunho", _id=f"call_rascunho_{fornecedor}_{len(ids)}", **args)


def concluir(resumo: str = "Pedidos preparados para revisão.") -> dict:
    return chamada("concluir", resumo=resumo)


def comparar() -> dict:
    return chamada("comparar_niveis_servico")


def posicao(cenario: str = "por_classe", justificativa: str = "O caixa e o risco de falta ficam equilibrados.") -> dict:
    """Precisa vir numa resposta depois de `comparar()`."""
    return chamada("recomendar_nivel", cenario=cenario, justificativa=justificativa)


def resumo_enviado(corpo: dict) -> dict:
    return json.loads(corpo["messages"][1]["content"].split("\n", 1)[1])


def agora_e_concluir(corpo: dict) -> list:
    """Roteiro padrão: consulta os cenários; depois, um rascunho por fornecedor com as compras de agora,
    a posição sobre o nível e conclui."""
    if not any(m["role"] == "tool" for m in corpo["messages"]):
        return [comparar()]
    por_fornecedor = {}
    for x in resumo_enviado(corpo)["compras_agora"]:
        por_fornecedor.setdefault(x["fornecedor"], []).append(x["id"])
    return [rascunho(f, ids) for f, ids in por_fornecedor.items()] + [posicao(), concluir()]


class ModeloFalso:
    """Cada resposta: lista de chamadas de ferramenta, dict (a mensagem inteira), int (status HTTP),
    httpx.Response, exceção, ou função(corpo enviado) que devolve um desses. A última se repete."""

    def __init__(self, *respostas, chave: str | None = CHAVE, modelo: str | None = "modelo-falso"):
        self.respostas = list(respostas) or [agora_e_concluir]
        self.enviados: list[dict] = []
        self.cabecalhos: list[dict] = []
        self.cliente = ClienteIA("https://modelo.exemplo/v1/", modelo, chave,
                                 transporte=httpx.MockTransport(self._responder))

    def _responder(self, pedido: httpx.Request) -> httpx.Response:
        corpo = json.loads(pedido.content)
        self.enviados.append(corpo)
        self.cabecalhos.append(dict(pedido.headers))
        r = self.respostas[min(len(self.enviados), len(self.respostas)) - 1]
        if callable(r):
            r = r(corpo)
        if isinstance(r, Exception):
            raise r
        if isinstance(r, httpx.Response):
            return r
        if isinstance(r, int):
            return httpx.Response(r, json={"error": "falha simulada"})
        if isinstance(r, list):
            r = {"role": "assistant", "content": None, "tool_calls": r}
        return httpx.Response(200, json={"choices": [{"message": r}]})
