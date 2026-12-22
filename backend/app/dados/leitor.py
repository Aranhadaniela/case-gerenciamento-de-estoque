"""Leitura dos CSVs. Tudo entra como TEXTO: assim, se um valor estiver errado,
sabemos dizer em qual linha. A conversão para número/data é feita no validador.
"""
import io

import pandas as pd

from app.esquemas.erros import ErroDados

# nome curto -> (nome do arquivo, colunas obrigatórias)
ARQUIVOS: dict[str, tuple[str, list[str]]] = {
    "skus": (
        "skus.csv",
        ["sku", "marca", "descricao", "categoria", "status", "custo_unitario",
         "preco_venda", "fornecedor", "unidade_compra", "moq"],
    ),
    "vendas": ("vendas_diarias.csv", ["sku", "data", "unidades_vendidas", "receita"]),
    "estoque": ("estoque_diario.csv", ["sku", "data", "estoque_disponivel"]),
    "compras": (
        "compras.csv",
        ["po_id", "fornecedor", "sku", "data_pedido", "data_recebimento", "quantidade", "unidade"],
    ),
    "fornecedores": ("fornecedores.csv", ["fornecedor", "nome_fornecedor"]),
}


def ler_arquivos(conteudos: dict[str, bytes]) -> tuple[dict[str, pd.DataFrame], list[ErroDados]]:
    """Recebe {nome_do_arquivo: bytes}. Devolve ({nome_curto: DataFrame}, erros).

    Cada DataFrame ganha a coluna `_linha` (linha no arquivo; o cabeçalho é a linha 1).
    Arquivos com problema de estrutura ficam de fora do resultado.
    """
    tabelas: dict[str, pd.DataFrame] = {}
    erros: list[ErroDados] = []

    for nome, (arquivo, colunas) in ARQUIVOS.items():
        if arquivo not in conteudos:
            erros.append(ErroDados(arquivo=arquivo, linha=None, motivo="arquivo ausente",
                                 como_corrigir="Envie este arquivo junto com os outros quatro."))
            continue
        try:
            texto = conteudos[arquivo].decode("utf-8-sig")
            # skip_blank_lines=False mantém a numeração das linhas correta.
            df = pd.read_csv(io.StringIO(texto), dtype=str, keep_default_na=False,
                             skip_blank_lines=False)
        except UnicodeDecodeError:
            erros.append(ErroDados(arquivo=arquivo, linha=None, motivo="arquivo não está em UTF-8",
                                 como_corrigir="Salve o arquivo como CSV em UTF-8 e envie de novo."))
            continue
        except pd.errors.EmptyDataError:
            erros.append(ErroDados(arquivo=arquivo, linha=None, motivo="arquivo vazio",
                                 como_corrigir="Envie o arquivo com o cabeçalho e as linhas de dados."))
            continue
        except pd.errors.ParserError:
            erros.append(ErroDados(arquivo=arquivo, linha=None, motivo="CSV mal formatado",
                                 como_corrigir="Confira se todas as linhas têm o mesmo número de colunas e se os textos com vírgula estão entre aspas."))
            continue

        df.columns = [str(c).strip() for c in df.columns]
        ausentes = [c for c in colunas if c not in df.columns]
        if ausentes:
            erros += [ErroDados(arquivo=arquivo, linha=1, campo=c, motivo=f"coluna ausente: {c}",
                                como_corrigir=f"Inclua a coluna {c} no cabeçalho (linha 1), com esse nome exato.")
                      for c in ausentes]
            continue

        df = df[colunas].fillna("").apply(lambda coluna: coluna.str.strip())
        df["_linha"] = range(2, len(df) + 2)
        df = df[~(df[colunas] == "").all(axis=1)]  # descarta linhas totalmente em branco
        tabelas[nome] = df.reset_index(drop=True)

    return tabelas, erros
