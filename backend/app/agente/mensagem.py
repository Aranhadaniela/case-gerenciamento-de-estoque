"""Texto do pedido para a pessoa copiar. Montado só pelo código, com nomes, quantidades e datas.
Nada é enviado a ninguém e nada daqui vai para o modelo."""
from datetime import date


def _data(texto: str) -> str:
    return f"{date.fromisoformat(texto):%d/%m/%Y}"


def _quantidade(item: dict) -> str:
    if item["caixas"] is not None:
        return f"{item['caixas']} caixa(s) com 12 ({item['quantidade_unidades']} un)"
    return f"{item['quantidade_unidades']} un"


def _entrega_pedida(item: dict, data_pedido: str) -> str:
    """Nessa data já não há estoque: a entrega tem de ser ANTES dela. Se não sobra dia nenhum, sem prometer data."""
    if item["data_estoque_acaba"] <= data_pedido:
        return "o quanto antes"
    return f"antes de {_data(item['data_estoque_acaba'])}"


def montar_mensagem(fornecedor: str, nome_fornecedor: str, data_pedido: str, pedido_ao_fornecedor: str,
                    itens: list[dict]) -> str:
    linhas = [f"Pedido de compra: {nome_fornecedor} ({fornecedor})", f"Data do pedido: {_data(data_pedido)}", ""]
    urgentes = []
    for i in itens:
        linhas += [f"- {i['sku']} | {i['marca']} | {i['descricao']}", f"  Quantidade: {_quantidade(i)}",
                   f"  Entrega prevista: {_data(i['chegada_prevista'])}"]
        if pedido_ao_fornecedor == "antecipar_entrega" and i["chega_depois_da_falta"]:
            urgentes.append(f"- {i['sku']}: entrega {_entrega_pedida(i, data_pedido)}")
    if urgentes:
        linhas += ["", "Pedimos antecipar a entrega dos itens abaixo, se possível:", *urgentes]
    return "\n".join(linhas + ["", "Pode confirmar o pedido e os prazos?"])
