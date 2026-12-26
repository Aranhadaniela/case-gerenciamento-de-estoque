"""Validação: confere tipos e vínculos. Reúne TODOS os erros antes de devolver.

As mensagens descrevem o problema sem repetir o valor (os dados são confidenciais).
"""
import numpy as np
import pandas as pd

from app.calculo.constantes import (CARACTERES_DE_CONTROLE, DATA_MAXIMA, DATA_MINIMA, MAX_CARACTERES_CODIGO,
                                    MAX_CARACTERES_TEXTO, MAX_DIAS_ESTOQUE_PREENCHIDO, MAX_DIAS_HISTORICO,
                                    MAX_DINHEIRO, MAX_INTEIRO, MIN_DINHEIRO, UNIDADES_POR_CAIXA)
from app.dados.leitor import ARQUIVOS
from app.esquemas.erros import ErroDados
from app.esquemas.parametros import CASAS_GUARDADAS, e_sobra_de_representacao

STATUS_VALIDOS = {"ativo", "descontinuado"}
UNIDADES_VALIDAS = {"un", "cx 12 un"}
PADRAO_DATA = r"^\d{4}-\d{2}-\d{2}$"


def _marcar(erros, tabela, df, mascara, motivo, campo=None, corrigir=""):
    arquivo = ARQUIVOS[tabela][0]
    for linha in df.loc[mascara, "_linha"]:
        erros.append(ErroDados(arquivo=arquivo, linha=int(linha), campo=campo, motivo=motivo,
                               como_corrigir=corrigir))


def _texto_obrigatorio(erros, tabela, df, colunas):
    for c in colunas:
        _marcar(erros, tabela, df, df[c] == "", f"campo obrigatório vazio: {c}", c,
                f"Preencha o campo {c} nesta linha ou remova a linha.")


def _textos(erros, tabela, df):
    """Tamanho e caracteres de todas as colunas de texto. Códigos são curtos e de uma linha só."""
    for c in ARQUIVOS[tabela][1]:
        codigo = c in ("sku", "fornecedor", "po_id")
        maximo = MAX_CARACTERES_CODIGO if codigo else MAX_CARACTERES_TEXTO
        _marcar(erros, tabela, df, df[c].str.len() > maximo, f"{c} passa de {maximo} caracteres", c,
                f"Encurte o campo {c} nesta linha.")
        proibidos = r"[\x00-\x1f\x7f]" if codigo else CARACTERES_DE_CONTROLE
        _marcar(erros, tabela, df, df[c].str.contains(proibidos, regex=True), f"caractere de controle em {c}", c,
                f"Apague quebras de linha e caracteres invisíveis do campo {c}.")


def _opcoes(erros, tabela, df, coluna, validos):
    ok = df[coluna].isin(validos) | (df[coluna] == "")  # vazio já foi acusado antes
    _marcar(erros, tabela, df, ~ok, f"valor não aceito em {coluna} (aceitos: {', '.join(sorted(validos))})", coluna,
            f"Use exatamente um destes valores em {coluna}: {', '.join(sorted(validos))}.")


def _data(erros, tabela, df, coluna, obrigatoria=True):
    bruto = df[coluna]
    formato_ok = bruto.str.match(PADRAO_DATA)
    convertida = pd.to_datetime(bruto.where(formato_ok), format="%Y-%m-%d", errors="coerce")
    vazio_permitido = (bruto == "") & (not obrigatoria)
    fora = (convertida < pd.Timestamp(DATA_MINIMA)) | (convertida > pd.Timestamp(DATA_MAXIMA))
    _marcar(erros, tabela, df, fora, f"data fora do intervalo aceito em {coluna}", coluna,
            f"Use em {coluna} uma data entre {DATA_MINIMA} e {DATA_MAXIMA}.")
    _marcar(erros, tabela, df, convertida.isna() & ~vazio_permitido,
            f"data inválida em {coluna} (esperado AAAA-MM-DD)", coluna,
            f"Escreva a data como AAAA-MM-DD, por exemplo 2026-01-31, e confira se ela existe no calendário.")
    df[coluna] = convertida


def _numero(erros, tabela, df, coluna, inteiro=False, minimo=None, estrito=False, maximo=None, resolucao=None,
            dinheiro=False):
    """`maximo` pode ser um número ou uma Series (um por linha). `resolucao`: menor valor positivo aceito.
    `dinheiro`: o banco guarda só `CASAS_GUARDADAS` casas, e mais do que isso é erro."""
    num = pd.to_numeric(df[coluna], errors="coerce").astype("float64")
    if maximo is None:
        maximo = MAX_INTEIRO if inteiro else MAX_DINHEIRO
    nao_numero = num.isna() | np.isinf(num)
    _marcar(erros, tabela, df, nao_numero, f"número inválido em {coluna}", coluna,
            f"Use só dígitos, com ponto como separador decimal (sem R$ nem milhar) em {coluna}.")
    invalido = nao_numero.copy()
    if inteiro:
        fracionado = ~nao_numero & (num != np.floor(num.where(~nao_numero, 0)))
        _marcar(erros, tabela, df, fracionado, f"{coluna} deve ser inteiro", coluna,
                f"Use um número inteiro (sem casas decimais) em {coluna}.")
        invalido |= fracionado
    if minimo is not None:
        abaixo = ~invalido & ((num <= minimo) if estrito else (num < minimo))
        _marcar(erros, tabela, df, abaixo,
                f"{coluna} deve ser {'maior que' if estrito else 'pelo menos'} {minimo}", coluna,
                f"Informe em {coluna} um valor {'maior que' if estrito else 'a partir de'} {minimo}.")
        invalido |= abaixo
    if resolucao is not None:
        pequeno = ~invalido & (num < resolucao)
        _marcar(erros, tabela, df, pequeno, f"{coluna} deve ser pelo menos {resolucao:.4f}", coluna,
                f"Informe em {coluna} um valor a partir de {resolucao:.4f}.")
        invalido |= pequeno
    acima = ~invalido & (num > maximo)
    _marcar(erros, tabela, df, acima, f"{coluna} é grande demais", coluna,
            f"Confira o valor de {coluna}: ele passa do máximo aceito.")
    invalido |= acima
    if dinheiro:
        # a mesma folga dos parâmetros: zeros no fim e sobra de representação passam
        demais = ~invalido & num.where(~invalido, 0).map(
            lambda v: not e_sobra_de_representacao(v, round(v, CASAS_GUARDADAS)))
        _marcar(erros, tabela, df, demais, f"{coluna} tem mais de {CASAS_GUARDADAS} casas decimais", coluna,
                f"Arredonde {coluna} para no máximo {CASAS_GUARDADAS} casas decimais.")
        invalido |= demais
    num = num.where(~invalido, 0)
    df[coluna] = num.astype("int64") if inteiro else num.astype("float64")


def _duplicados(erros, tabela, df, chaves, motivo):
    _marcar(erros, tabela, df, df.duplicated(subset=chaves, keep="first"), motivo, ", ".join(chaves),
            f"Deixe só uma linha para cada combinação de {', '.join(chaves)}.")


def _conflitos(erros, tabela, df, chaves, valores):
    """Mesma chave com valores diferentes é erro. Linhas totalmente idênticas não são
    erro aqui: a limpeza as remove e gera alerta."""
    distintos = df.drop_duplicates(subset=chaves + valores)
    _marcar(erros, tabela, distintos, distintos.duplicated(subset=chaves, keep=False),
            "mesma chave (sku e data) com valores diferentes", "sku, data",
            "Deixe só uma linha por SKU e data, com o valor correto.")


def _maximo_de_unidades(unidade: pd.Series) -> pd.Series:
    """Em caixa, o limite vale depois de converter para unidades."""
    return pd.Series(np.where(unidade == "cx 12 un", MAX_INTEIRO // UNIDADES_POR_CAIXA, MAX_INTEIRO),
                     index=unidade.index)


def _erro_do_arquivo(erros, tabela, motivo, corrigir):
    erros.append(ErroDados(arquivo=ARQUIVOS[tabela][0], linha=None, motivo=motivo, como_corrigir=corrigir))


def _conferir_conjunto(erros, t):
    """O que depende das tabelas juntas. Só roda com as linhas já válidas."""
    vendas, estoque = t["vendas"], t["estoque"]
    if vendas.empty and estoque.empty:
        _erro_do_arquivo(erros, "estoque", "vendas e estoque sem nenhuma linha: não há data de referência",
                         "Envie vendas_diarias.csv ou estoque_diario.csv com pelo menos uma linha.")
        return
    leituras = estoque[estoque["estoque_disponivel"] >= 0]
    datas = pd.concat([vendas["data"], estoque["data"]])
    data_ref = datas.max()
    if (data_ref - datas.min()).days > MAX_DIAS_HISTORICO:
        _erro_do_arquivo(erros, "estoque", f"histórico com mais de {MAX_DIAS_HISTORICO} dias",
                         "Confira as datas de vendas e estoque ou envie um período menor.")
        return
    primeiras = leituras.groupby("sku")["data"].min()
    if ((data_ref - primeiras).dt.days + 1).sum() > MAX_DIAS_ESTOQUE_PREENCHIDO:
        _erro_do_arquivo(erros, "estoque", "SKUs e dias demais para calcular",
                         "Envie um período menor ou menos SKUs.")


def validar(tabelas: dict[str, pd.DataFrame]) -> tuple[dict[str, pd.DataFrame], list[ErroDados]]:
    """Converte os tipos e devolve (tabelas tipadas, erros). Só use as tabelas se erros == []."""
    erros: list[ErroDados] = []
    t = {nome: df.copy() for nome, df in tabelas.items()}

    if "fornecedores" in t:
        df = t["fornecedores"]
        _texto_obrigatorio(erros, "fornecedores", df, ["fornecedor", "nome_fornecedor"])
        _textos(erros, "fornecedores", df)
        _duplicados(erros, "fornecedores", df, ["fornecedor"], "fornecedor duplicado no cadastro")

    if "skus" in t:
        df = t["skus"]
        _texto_obrigatorio(erros, "skus", df, ["sku", "fornecedor", "status", "unidade_compra"])
        _textos(erros, "skus", df)
        _opcoes(erros, "skus", df, "status", STATUS_VALIDOS)
        _opcoes(erros, "skus", df, "unidade_compra", UNIDADES_VALIDAS)
        _numero(erros, "skus", df, "custo_unitario", minimo=0, estrito=True,  # custo <= 0 bloqueia
                resolucao=MIN_DINHEIRO, dinheiro=True)
        _numero(erros, "skus", df, "preco_venda", minimo=0, estrito=True,     # preço <= 0 bloqueia
                resolucao=MIN_DINHEIRO, dinheiro=True)
        _numero(erros, "skus", df, "moq", inteiro=True, minimo=1, maximo=_maximo_de_unidades(df["unidade_compra"]))
        _duplicados(erros, "skus", df, ["sku"], "SKU duplicado no cadastro")
        if "fornecedores" in t:
            _marcar(erros, "skus", df, ~df["fornecedor"].isin(t["fornecedores"]["fornecedor"])
                    & (df["fornecedor"] != ""), "fornecedor fora do cadastro de fornecedores", "fornecedor",
                    "Inclua o fornecedor em fornecedores.csv ou corrija o código nesta linha.")

    skus_cadastrados = t["skus"]["sku"] if "skus" in t else None

    def sku_no_cadastro(tabela, df):
        if skus_cadastrados is not None:
            _marcar(erros, tabela, df, ~df["sku"].isin(skus_cadastrados) & (df["sku"] != ""),
                    "SKU fora do cadastro", "sku",
                    "Inclua o SKU em skus.csv ou corrija o código nesta linha.")

    if "vendas" in t:
        df = t["vendas"]
        _texto_obrigatorio(erros, "vendas", df, ["sku"])
        _textos(erros, "vendas", df)
        _data(erros, "vendas", df, "data")
        _numero(erros, "vendas", df, "unidades_vendidas", inteiro=True, minimo=0)
        _numero(erros, "vendas", df, "receita", minimo=0, dinheiro=True)
        sku_no_cadastro("vendas", df)
        _conflitos(erros, "vendas", df, ["sku", "data"], ["unidades_vendidas", "receita"])

    if "estoque" in t:
        df = t["estoque"]
        _texto_obrigatorio(erros, "estoque", df, ["sku"])
        _textos(erros, "estoque", df)
        _data(erros, "estoque", df, "data")
        _numero(erros, "estoque", df, "estoque_disponivel", inteiro=True,  # negativo é tratado na limpeza
                minimo=-MAX_INTEIRO)
        sku_no_cadastro("estoque", df)
        _conflitos(erros, "estoque", df, ["sku", "data"], ["estoque_disponivel"])

    if "compras" in t:
        df = t["compras"]
        _texto_obrigatorio(erros, "compras", df, ["po_id", "fornecedor", "sku", "unidade"])
        _textos(erros, "compras", df)
        _opcoes(erros, "compras", df, "unidade", UNIDADES_VALIDAS)
        _data(erros, "compras", df, "data_pedido")
        _data(erros, "compras", df, "data_recebimento", obrigatoria=False)
        _numero(erros, "compras", df, "quantidade", inteiro=True, minimo=0, estrito=True,
                maximo=_maximo_de_unidades(df["unidade"]))
        sku_no_cadastro("compras", df)
        if "fornecedores" in t:
            _marcar(erros, "compras", df, ~df["fornecedor"].isin(t["fornecedores"]["fornecedor"])
                    & (df["fornecedor"] != ""), "fornecedor fora do cadastro de fornecedores", "fornecedor",
                    "Inclua o fornecedor em fornecedores.csv ou corrija o código nesta linha.")
        _marcar(erros, "compras", df, df["data_recebimento"] < df["data_pedido"],
                "data_recebimento anterior a data_pedido", "data_recebimento",
                "Confira as duas datas: o recebimento não pode vir antes do pedido.")
        _duplicados(erros, "compras", df, ["po_id", "sku"], "po_id e sku repetidos")

    if "vendas" in t and "estoque" in t and not erros:
        _conferir_conjunto(erros, t)

    return t, erros
