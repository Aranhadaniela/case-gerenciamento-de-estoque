"""Limpeza: correções automáticas. Cada passo é uma função pura que devolve
(tabela corrigida, alertas). Só rode depois que a validação não achou erros.
"""
import numpy as np
import pandas as pd

from app.calculo.constantes import UNIDADES_POR_CAIXA
from app.esquemas.erros import AlertaDados



def _alerta(alertas, tipo, textos, quantidade):
    """`textos`: (para um, para vários)."""
    if quantidade > 0:
        alertas.append(AlertaDados(tipo=tipo, descricao=textos[0] if quantidade == 1 else textos[1], quantidade=int(quantidade)))


def remover_duplicados_identicos(df: pd.DataFrame, tipo: str, textos: tuple[str, str]):
    """Remove linhas 100% iguais (ignorando o número da linha no arquivo)."""
    colunas = [c for c in df.columns if c != "_linha"]
    limpo = df.drop_duplicates(subset=colunas, keep="first")
    alertas: list[AlertaDados] = []
    _alerta(alertas, tipo, textos, len(df) - len(limpo))
    return limpo.reset_index(drop=True), alertas


def converter_compras_para_unidades(compras: pd.DataFrame):
    """Caixa vira unidade (1 caixa = 12). Guarda a quantidade e a unidade originais."""
    c = compras.copy()
    c["quantidade_original"] = c["quantidade"]
    c["unidade_original"] = c["unidade"]
    em_caixa = c["unidade"] == "cx 12 un"
    c.loc[em_caixa, "quantidade"] = c.loc[em_caixa, "quantidade"] * UNIDADES_POR_CAIXA
    alertas: list[AlertaDados] = []
    _alerta(alertas, "compras_em_caixa_convertidas",
            ("linha de compra em caixa convertida para unidades",
             "linhas de compra em caixa convertidas para unidades"), em_caixa.sum())
    return c.drop(columns=["unidade"]), alertas


def remover_estoque_negativo(estoque: pd.DataFrame):
    """Saldo negativo é leitura inválida: a linha sai e o dia será preenchido pela conta."""
    negativo = estoque["estoque_disponivel"] < 0
    alertas: list[AlertaDados] = []
    _alerta(alertas, "estoque_negativo_invalido",
            ("leitura de estoque negativa tratada como inválida",
             "leituras de estoque negativas tratadas como inválidas"), negativo.sum())
    return estoque[~negativo].reset_index(drop=True), alertas


def data_de_referencia(vendas: pd.DataFrame, estoque: pd.DataFrame) -> pd.Timestamp:
    """A data mais recente encontrada nas vendas e no estoque."""
    return pd.concat([vendas["data"], estoque["data"]]).max()


def _serie_diaria(serie_por_sku_e_data: pd.Series, sku: str, dias: pd.DatetimeIndex) -> np.ndarray:
    try:
        por_data = serie_por_sku_e_data.loc[sku]
    except KeyError:
        return np.zeros(len(dias), dtype="int64")
    return por_data.reindex(dias, fill_value=0).to_numpy(dtype="int64")


def preencher_estoque(estoque: pd.DataFrame, vendas: pd.DataFrame, compras: pd.DataFrame,
                      data_ref: pd.Timestamp):
    """Preenche dias sem leitura, da primeira leitura de cada SKU até a data de referência:

        saldo do dia = saldo anterior + recebido - vendido

    - o dia ganha origem "calculado";
    - se a conta der negativo, o saldo vira 0 e a origem é "ajustado" (dado inconsistente);
    - antes da primeira leitura não inventamos saldo.
    """
    vendidos = vendas.groupby(["sku", "data"])["unidades_vendidas"].sum()
    recebidos = (compras.dropna(subset=["data_recebimento"])
                 .groupby(["sku", "data_recebimento"])["quantidade"].sum())
    recebidos.index = recebidos.index.set_names(["sku", "data"])

    linhas_sku, linhas_data, linhas_saldo, linhas_origem = [], [], [], []
    for sku, leituras in estoque.groupby("sku"):
        dias = pd.date_range(leituras["data"].min(), data_ref)
        lido = dict(zip(leituras["data"], leituras["estoque_disponivel"]))
        vendido = _serie_diaria(vendidos, sku, dias)
        recebido = _serie_diaria(recebidos, sku, dias)
        saldo = 0
        for i, dia in enumerate(dias):
            if dia in lido:
                saldo, origem = int(lido[dia]), "lido"
            else:
                conta = saldo + int(recebido[i]) - int(vendido[i])
                saldo, origem = (conta, "calculado") if conta >= 0 else (0, "ajustado")
            linhas_sku.append(sku)
            linhas_data.append(dia)
            linhas_saldo.append(saldo)
            linhas_origem.append(origem)

    completo = pd.DataFrame({"sku": linhas_sku, "data": linhas_data,
                             "estoque_disponivel": np.array(linhas_saldo, dtype="int64"),
                             "origem": linhas_origem})
    alertas: list[AlertaDados] = []
    conta = "pela conta (saldo anterior + recebido - vendido)"
    _alerta(alertas, "dias_preenchidos", (f"dia sem leitura preenchido {conta}", f"dias sem leitura preenchidos {conta}"),
            (completo["origem"] == "calculado").sum())
    _alerta(alertas, "dias_ajustados_para_zero", ("dia em que a conta deu negativo e o saldo foi limitado a zero",
                                                  "dias em que a conta deu negativo e o saldo foi limitado a zero"),
            (completo["origem"] == "ajustado").sum())
    return completo, alertas


def alertar_vendas_sem_saldo_anterior(vendas: pd.DataFrame, estoque_completo: pd.DataFrame):
    """Vendas de antes da primeira leitura (ou de SKU sem nenhuma leitura) são mantidas."""
    primeira = estoque_completo.groupby("sku")["data"].min()
    primeira_da_venda = pd.to_datetime(vendas["sku"].map(primeira))
    sem_saldo = primeira_da_venda.isna() | (vendas["data"] < primeira_da_venda)
    alertas: list[AlertaDados] = []
    _alerta(alertas, "vendas_antes_da_primeira_leitura",
            ("linha de venda mantida, mas sem saldo de estoque anterior",
             "linhas de venda mantidas, mas sem saldo de estoque anterior"), sem_saldo.sum())
    return alertas


def limpar(tabelas: dict[str, pd.DataFrame]):
    """Aplica todos os passos. Devolve (tabelas limpas sem a coluna _linha, alertas)."""
    alertas: list[AlertaDados] = []
    skus, fornecedores = tabelas["skus"], tabelas["fornecedores"]

    data_ref = data_de_referencia(tabelas["vendas"], tabelas["estoque"])

    vendas, a = remover_duplicados_identicos(tabelas["vendas"], "vendas_duplicadas_removidas",
                                             ("linha de venda idêntica removida",
                                              "linhas de venda idênticas removidas"))
    alertas += a
    estoque, a = remover_duplicados_identicos(tabelas["estoque"], "estoque_duplicado_removido",
                                              ("linha de estoque idêntica removida",
                                               "linhas de estoque idênticas removidas"))
    alertas += a
    compras, a = converter_compras_para_unidades(tabelas["compras"])
    alertas += a
    estoque, a = remover_estoque_negativo(estoque)
    alertas += a
    estoque_completo, a = preencher_estoque(estoque, vendas, compras, data_ref)
    alertas += a
    alertas += alertar_vendas_sem_saldo_anterior(vendas, estoque_completo)
    _alerta(alertas, "skus_sem_leitura_de_estoque", ("produto sem nenhuma leitura de estoque válida",
                                                     "produtos sem nenhuma leitura de estoque válida"),
            (~skus["sku"].isin(estoque_completo["sku"])).sum())

    limpas = {"fornecedores": fornecedores, "skus": skus, "vendas": vendas,
              "estoque": estoque_completo, "compras": compras}
    limpas = {nome: df.drop(columns=["_linha"], errors="ignore") for nome, df in limpas.items()}
    return limpas, alertas
