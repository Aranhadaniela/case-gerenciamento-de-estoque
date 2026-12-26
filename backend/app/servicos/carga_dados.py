"""Serviço da carga: ler -> validar -> limpar -> gravar (tudo ou nada)."""
import pandas as pd
from sqlalchemy.orm import Session

from app.calculo.constantes import MAX_INTEIRO
from app.dados.leitor import ARQUIVOS, ler_arquivos
from app.dados.limpeza import limpar
from app.dados.validador import validar
from app.esquemas.erros import AlertaDados, ErroDados, ResultadoCarga
from app.repositorios import carga_repo, dados_repo

LIMITE_ERROS_POR_ARQUIVO = 100
# Quem precisa de quem para conferir os vínculos (SKU e fornecedor do cadastro).
DEPENDENCIAS = {"skus": ["fornecedores"], "vendas": ["skus"], "estoque": ["skus"],
                "compras": ["skus", "fornecedores"]}


def processar_detalhado(conteudos: dict[str, bytes]) -> dict:
    """Faz tudo menos gravar. Devolve tabelas (None se houver erro), erros, alertas,
    linhas lidas por tabela e quais arquivos puderam ser lidos."""
    lidas, erros = ler_arquivos(conteudos)
    linhas_lidas = {nome: len(df) for nome, df in lidas.items()}
    tipadas, erros_validacao = validar(lidas)
    erros = erros + erros_validacao
    if erros:
        return {"tabelas": None, "erros": erros, "alertas": [], "linhas_lidas": linhas_lidas,
                "arquivos_lidos": set(lidas)}
    limpas, alertas = limpar(tipadas)
    if limpas["estoque"].empty:  # sem nenhum saldo válido não há o que calcular
        erros = [ErroDados(arquivo=ARQUIVOS["estoque"][0], linha=None,
                           motivo="nenhuma leitura de estoque válida (zero ou mais)",
                           como_corrigir="Envie estoque_diario.csv com pelo menos um saldo que não seja negativo.")]
        return {"tabelas": None, "erros": erros, "alertas": [], "linhas_lidas": linhas_lidas,
                "arquivos_lidos": set(lidas)}
    # Os saldos de cada dia só existem depois do preenchimento: é neles que o limite do banco vale.
    if (limpas["estoque"]["estoque_disponivel"] > MAX_INTEIRO).any():
        erros = [ErroDados(arquivo=ARQUIVOS["compras"][0], linha=None,
                           motivo="saldo de estoque calculado grande demais",
                           como_corrigir="Confira as quantidades em compras.csv e estoque_diario.csv.")]
        return {"tabelas": None, "erros": erros, "alertas": [], "linhas_lidas": linhas_lidas,
                "arquivos_lidos": set(lidas)}
    return {"tabelas": limpas, "erros": [], "alertas": alertas, "linhas_lidas": linhas_lidas,
            "arquivos_lidos": set(lidas)}


def processar(conteudos: dict[str, bytes]
              ) -> tuple[dict[str, pd.DataFrame] | None, list[ErroDados], list[AlertaDados]]:
    """Versão curta (usada pelos scripts e testes): (tabelas, erros, alertas)."""
    r = processar_detalhado(conteudos)
    return r["tabelas"], r["erros"], r["alertas"]


def situacao_dos_arquivos(erros: list[ErroDados], arquivos_lidos: set[str]) -> list[dict]:
    """Os 5 arquivos, cada um com situação, total de erros e a lista (limitada).
    com_erro: o próprio arquivo tem erro. nao_conferido: não deu para conferir os vínculos porque
    um arquivo de que ele depende não pôde ser lido. ok: o resto."""
    resultado = []
    for nome, (arquivo, _) in ARQUIVOS.items():
        dele = [e for e in erros if e.arquivo == arquivo]
        if dele:
            situacao = "com_erro"
        elif any(d not in arquivos_lidos for d in DEPENDENCIAS.get(nome, [])):
            situacao = "nao_conferido"
        else:
            situacao = "ok"
        resultado.append({"arquivo": arquivo, "situacao": situacao, "quantidade_erros": len(dele),
                          "erros_omitidos": max(len(dele) - LIMITE_ERROS_POR_ARQUIVO, 0),
                          "erros": dele[:LIMITE_ERROS_POR_ARQUIVO]})
    return resultado


def _registro_da_carga(linhas_lidas: dict[str, int], gravadas: dict[str, int],
                       alertas: list[AlertaDados]) -> tuple[list[dict], list[dict]]:
    arquivos = [{"arquivo": arquivo, "linhas_lidas": int(linhas_lidas.get(nome, 0)),
                 "linhas_gravadas": int(gravadas.get(nome, 0))} for nome, (arquivo, _) in ARQUIVOS.items()]
    ajustes = [{"tipo": a.tipo, "quantidade": int(a.quantidade), "explicacao": a.descricao} for a in alertas]
    return arquivos, ajustes


def gravar(sessao: Session, conjunto_id: int, processado: dict) -> ResultadoCarga:
    """Grava no conjunto (que precisa estar vazio) o resultado sem erros de `processar_detalhado`.
    Não faz commit."""
    gravadas = dados_repo.inserir_dados(sessao, conjunto_id, processado["tabelas"])
    arquivos, ajustes = _registro_da_carga(processado["linhas_lidas"], gravadas, processado["alertas"])
    carga_repo.gravar_ultima_carga(sessao, conjunto_id, arquivos, ajustes)
    return ResultadoCarga(ok=True, erros=[], alertas=processado["alertas"], linhas_gravadas=gravadas,
                          arquivos=situacao_dos_arquivos([], processado["arquivos_lidos"]))


def recusada(processado: dict) -> ResultadoCarga:
    return ResultadoCarga(ok=False, erros=processado["erros"], alertas=[], linhas_gravadas={},
                          arquivos=situacao_dos_arquivos(processado["erros"], processado["arquivos_lidos"]))


def carregar(conteudos: dict[str, bytes], sessao: Session, conjunto_id: int) -> ResultadoCarga:
    """Substitui os dados de um conjunto e confirma a transação. Com erro nos arquivos, o banco nem é
    tocado; se a gravação falhar no meio, o rollback devolve tudo como estava."""
    processado = processar_detalhado(conteudos)
    if processado["erros"]:
        return recusada(processado)
    try:
        dados_repo.apagar_dados(sessao, conjunto_id)
        resultado = gravar(sessao, conjunto_id, processado)
        sessao.commit()
    except Exception:
        sessao.rollback()
        raise
    return resultado
