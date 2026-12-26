"""Conferências feitas pelo código sobre o que o agente pede. Funções puras; `ErroDeRegra` volta
ao modelo em linguagem clara para ele corrigir."""
import re

from app.calculo.compras import GRUPO_FORA

PEDIDOS_AO_FORNECEDOR = ("nenhum", "antecipar_entrega")
TAMANHO_MAXIMO_TEXTO = 2000


class ErroDeRegra(Exception):
    pass


def texto_sem_numeros(texto, campo: str, codigos) -> str:
    """Textos do agente não têm algarismos, a não ser dentro de um código de SKU ou de fornecedor."""
    if not isinstance(texto, str) or not texto.strip():
        raise ErroDeRegra(f"Preencha o texto em '{campo}'.")
    if len(texto) > TAMANHO_MAXIMO_TEXTO:
        raise ErroDeRegra(f"O texto em '{campo}' é longo demais. Resuma.")
    resto = texto
    alternativas = "|".join(re.escape(c) for c in sorted((str(c) for c in codigos if c), key=len, reverse=True))
    if alternativas:
        resto = re.sub(rf"(?<!\w)(?:{alternativas})(?!\w)", " ", resto)
    if any(c.isnumeric() for c in resto):
        raise ErroDeRegra(f"O texto em '{campo}' tem números. Reescreva sem quantidades, valores, datas, prazos "
                          "nem percentuais (os números aparecem ao lado, vindos do código). Só códigos de SKU e "
                          "de fornecedor podem ter algarismos; não escreva ids como SKU#ordem.")
    return texto.strip()


# Quando o estoque acaba é fato do código. Conferência por palavras: barra as formas comuns, não todas.
_FALA_DE_ESTOQUE_ACABANDO = re.compile(
    r"estoque[^.;]{0,40}\b(acab|esgot|zer)|\b(acab|esgot|zer)\w*[^.;]{0,20}estoque|"
    r"\b(antes|depois) d[ae] (\w+ )?chegada|\bchega\w* (antes|depois)\b", re.IGNORECASE)


def texto_sem_datas_de_estoque(texto: str, campo: str) -> str:
    if _FALA_DE_ESTOQUE_ACABANDO.search(texto):
        raise ErroDeRegra(f"O texto em '{campo}' afirma quando o estoque acaba ou quando a compra chega. Explique "
                          "só a sua decisão (juntar, antecipar, segurar); esses fatos o app já mostra.")
    return texto


def conferir_rascunho(fornecedor: str, ids: list, pedido: str, itens: dict, fornecedores: set,
                      em_rascunho: set, seguradas: set, ja_aprovadas: set) -> None:
    """`itens` é o dicionário do Contexto. Não muda nada: ou passa inteiro, ou levanta ErroDeRegra."""
    if fornecedor not in fornecedores:
        raise ErroDeRegra("Fornecedor desconhecido. Use um código de fornecedor das sugestões.")
    if pedido not in PEDIDOS_AO_FORNECEDOR:
        raise ErroDeRegra("pedido_ao_fornecedor deve ser 'nenhum' ou 'antecipar_entrega'.")
    if not ids or not all(isinstance(i, str) for i in ids):
        raise ErroDeRegra("Informe em 'ids' ao menos um id de sugestão.")
    if len(set(ids)) != len(ids):
        raise ErroDeRegra("Há ids repetidos na lista.")
    problemas = []
    for i in ids:
        if i not in itens:
            problemas.append(f"{i}: esse id não existe.")
            continue
        x = itens[i]
        if x["fornecedor"] != fornecedor:
            problemas.append(f"{i}: é do fornecedor {x['fornecedor']}, não de {fornecedor}.")
        if i in ja_aprovadas:
            problemas.append(f"{i}: já está em um rascunho aprovado.")
        elif i in em_rascunho:
            problemas.append(f"{i}: já está em outro rascunho.")
        elif i in seguradas:
            problemas.append(f"{i}: você já segurou essa sugestão.")
        if x["grupo"] == GRUPO_FORA:
            problemas.append(f"{i}: não cabe no orçamento.")
        elif x["antecipacao"] is None:
            problemas.append(f"{i}: a data limite fica depois do período de revisão; cedo demais para comprar.")
        anterior = f"{x['sku']}#{x['ordem'] - 1}"
        if x["ordem"] > 1 and not (anterior in ids or anterior in em_rascunho or anterior in ja_aprovadas):
            problemas.append(f"{i}: só entra se {anterior} também estiver em um rascunho ou aprovada.")
    if problemas:
        raise ErroDeRegra("Rascunho recusado. " + " ".join(problemas))
    if pedido == "antecipar_entrega" and not any(itens[i]["antecipacao"]["chega_depois_da_falta"] for i in ids):
        raise ErroDeRegra("antecipar_entrega só vale quando algum item chega depois de o estoque acabar. "
                          "Use 'nenhum'.")
