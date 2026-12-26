"""Conferências feitas pelo código sobre o que o agente pede. Funções puras; `ErroDeRegra` volta
ao modelo em linguagem clara para ele corrigir."""
import re
import unicodedata

from app.calculo.compras import GRUPO_FORA

PEDIDOS_AO_FORNECEDOR = ("nenhum", "antecipar_entrega")
TAMANHO_MAXIMO_TEXTO = 2000


class ErroDeRegra(Exception):
    pass


def sem_acentos(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()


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


# A justificativa do nível não pode dizer o contrário da escolha. Conferência por palavras, larga de
# propósito: barra as formas de quem RECOMENDA, e deixa passar comparações, negações e hipóteses.
_NEGA = re.compile(r"\b(nao|nem|sem|em vez de|ao inves de|no lugar de|em lugar de|antes de|do que|deixar de)\b")
_RECOMENDA = (r"\b(?:recomend\w+|sugiro|sugerimos|proponho|propomos|vamos|devemos|opto por|optamos por|escolho|"
              r"escolhemos|decidi|melhor|vale|convem)\s+(?:a\s+|uma\s+)?")
_DO_NIVEL = r"\s+(?:o |de |para |do )?(?:um )?(?:nivel|cenario)\b"
_TROCA = re.compile(
    _RECOMENDA + r"(?:trocar|mudar|subir|aumentar|elevar|reduzir|baixar|diminuir|troca|mudanca)" + _DO_NIVEL
    + r"|\b(?:trocamos|mudamos|troco|mudo|subimos|aumentamos|elevamos|reduzimos|baixamos|diminuimos)" + _DO_NIVEL)
_OBJETO_DE_MANTER = (r"\s+(?:com )?(?:o |a |no )?(?:mesmo |mesma )?"
                     r"(?:nivel|cenario|atual|configuracao|politica|como esta)\b")
_MANTEM = re.compile(
    _RECOMENDA + r"(?:manter|permanecer|continuar|manutencao d[oe])" + _OBJETO_DE_MANTER
    + r"|\b(?:mantemos|mantenho|permanecemos|continuamos)" + _OBJETO_DE_MANTER)
# Começar a frase por "trocar/manter o nível" também é recomendar, salvo hipótese ou ressalva.
_COMECA_TROCANDO = re.compile(r"^(?:trocar|mudar|trocando|mudando|troca|mudanca)" + _DO_NIVEL)
_COMECA_MANTENDO = re.compile(r"^(?:manter|mantendo|manutencao d[oe])" + _OBJETO_DE_MANTER)
_RESSALVA = re.compile(r"\b(nao|nem|mas|porem|deixa\w*|arrisc\w*|mais risco|\w+[aei]ria[m]?)\b")
# "por classe" só cabe, com níveis iguais, como aquilo que se deixa ou se compara.
_DEIXA_POR_CLASSE = r"\b(nao|nem|em vez d\w*|ao inves d\w*|no lugar d\w*|do que|sair d\w*|deixar\w*|abandon\w*|"
_HAVIA_POR_CLASSE = r"troc\w*|substitu\w*|passar d\w*|atual|hoje|em uso|em relacao a\w*|comparad\w*)\b"


def contradicao_do_nivel(texto: str, iguais: bool, em_uso_iguais: bool, manter: bool) -> str | None:
    """O que o texto afirma ao contrário da escolha, ou None. `iguais`: os níveis escolhidos são os mesmos
    para as três classes; `em_uso_iguais`: os em uso também; `manter`: a escolha é não mudar."""
    for frase in re.split(r"[.;!?]+", sem_acentos(texto)):
        frase = frase.strip()
        if iguais and (achado := re.search(r"\bpor classe\b", frase)):
            antes = frase[:achado.start()]
            marcas = _DEIXA_POR_CLASSE + (_HAVIA_POR_CLASSE if not em_uso_iguais else r"troc\w*|substitu\w*)\b")
            if manter or not re.search(marcas, antes):
                return "diz 'por classe', mas os níveis escolhidos são iguais para todas as classes"
        recomenda, comeca = (_TROCA, _COMECA_TROCANDO) if manter else (_MANTEM, _COMECA_MANTENDO)
        achado = recomenda.search(frase)
        afirma = bool(achado) and not _NEGA.search(frase[:achado.start()])
        if afirma or (comeca.search(frase) and not _RESSALVA.search(frase)):
            return ("fala em trocar, mas a escolha é manter o nível em uso" if manter
                    else "fala em manter, mas a escolha é trocar o nível em uso")
    return None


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
