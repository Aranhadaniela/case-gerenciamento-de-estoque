"""Mini-arquivos CSV para os testes: poucos SKUs e números fáceis de conferir à mão."""
import pandas as pd

from app.dados.leitor import ARQUIVOS

CABECALHOS = {nome: colunas for nome, (_, colunas) in ARQUIVOS.items()}


def csv_bytes(nome: str, linhas: list[tuple]) -> bytes:
    texto = ",".join(CABECALHOS[nome]) + "\n" + "".join(",".join(map(str, l)) + "\n" for l in linhas)
    return texto.encode("utf-8")


def conteudos_validos(**trocas) -> dict[str, bytes]:
    """Um conjunto mínimo e válido: 2 SKUs, 1 fornecedor. Troque tabelas com nome=linhas."""
    base = {
        "fornecedores": [("F1", "Forn Um")],
        "skus": [("A", "m", "d", "c", "ativo", "2.50", "5.00", "F1", "un", 10),
                 ("B", "m", "d", "c", "descontinuado", "1.00", "2.00", "F1", "cx 12 un", 2)],
        "vendas": [("A", "2025-01-02", 3, "15.00")],
        "estoque": [("A", "2025-01-01", 10), ("A", "2025-01-02", 7)],
        "compras": [("P1", "F1", "A", "2025-01-01", "2025-01-01", 5, "un")],
    }
    base.update(trocas)
    return {ARQUIVOS[nome][0]: csv_bytes(nome, linhas) for nome, linhas in base.items()}


def tabela(nome: str, linhas: list[tuple]) -> pd.DataFrame:
    """DataFrame bruto (texto) com _linha, como sai do leitor."""
    df = pd.DataFrame(linhas, columns=CABECALHOS[nome]).astype(str)
    df["_linha"] = range(2, len(df) + 2)
    return df
