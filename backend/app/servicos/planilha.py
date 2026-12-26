"""Planilha .xlsx do plano de compras. Usa os MESMOS objetos de resultado da API (totais idênticos).

Cuidados: datas são datas de verdade (formato DD/MM/AAAA); dinheiro em R$; texto que começa com
= + - @ | (mesmo depois de espaços), tabulação ou retorno
de linha é gravado como TEXTO (nunca vira fórmula)."""
import io
from datetime import date, datetime

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.esquemas.base import limpar
from app.repositorios import acoes_repo
from app.servicos import compras as servico_compras
from app.servicos import estoque_parado as servico_parado
from app.servicos import listagens
from app.servicos.aprovadas import do_espaco as aprovadas_do_espaco
from app.servicos.entradas import Escopo, carregar_entradas

FORMATO_DATA = "DD/MM/YYYY"
FORMATO_REAIS = '"R$" #,##0.00'
FORMATO_NUMERO = "#,##0.00"
FORMATO_INTEIRO = "#,##0"
PERIGOSOS = ("=", "+", "-", "@", "|")
LARGURA_MAXIMA = 60

ROTULO_GRUPO = {"agora": "agora", "proximas": "próximas", "fora_do_orcamento": "fora do orçamento"}
ROTULO_MOTIVO_COMPRA = {"ponto_de_pedido": "Posição chegou ao ponto de pedido",
                        "reforco_estoque_seguranca": "Reforço do estoque de segurança"}
ROTULO_MOTIVO_ORCAMENTO = {"margem_negativa_ou_zero": "Margem negativa ou zero",
                           "nao_cabe_no_saldo": "Não cabe no saldo restante do orçamento",
                           "depende_da_compra_anterior": "Depende da compra anterior do SKU, que ficou fora"}
ROTULO_MOTIVO_PARADO = {"descontinuado_com_estoque": "Descontinuado com estoque",
                        "sem_venda_90_dias": "Sem venda há 90 dias ou mais",
                        "cobertura_acima_do_limite": "Estoque para muitos dias"}
ROTULO_ACAO = {"liquidar": "Liquidar", "pausar_compras_e_avaliar_promocao": "Pausar compras e avaliar promoção"}
ROTULO_DECISAO = {"pendente": "Pendente", "em_analise": "Em análise", "decidido": "Decidido"}
ROTULO_NAO_AVALIADO = {"sem_demanda_conhecida": "Sem demanda conhecida", "demanda_zero": "Demanda zero"}


def _escrever(ws, linha: int, coluna: int, valor, formato: str | None = None):
    valor = limpar(valor)
    celula = ws.cell(row=linha, column=coluna)
    if isinstance(valor, str) and (valor.lstrip().startswith(PERIGOSOS) or valor.startswith(("\t", "\r"))):
        celula.value = valor
        celula.data_type = "s"  # texto, nunca fórmula
    else:
        celula.value = valor
    if isinstance(valor, (date, datetime)):
        celula.number_format = FORMATO_DATA
    elif formato and valor is not None and not isinstance(valor, str):
        celula.number_format = formato
    return celula


def _tabela(ws, colunas: list[tuple[str, str | None]], linhas: list[list]):
    """colunas: [(título, formato)]. Cabeçalho em negrito e com cor, congelado, com filtro e larguras."""
    for j, (titulo, _) in enumerate(colunas, start=1):
        c = ws.cell(row=1, column=j, value=titulo)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="305496")
    for i, linha in enumerate(linhas, start=2):
        for j, valor in enumerate(linha, start=1):
            _escrever(ws, i, j, valor, colunas[j - 1][1])
    ws.freeze_panes = "A2"
    if linhas:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(colunas))}{len(linhas) + 1}"
    for j, (titulo, _) in enumerate(colunas, start=1):
        maior = max([len(str(titulo))] + [len(str(l[j - 1])) if l[j - 1] is not None else 0 for l in linhas[:500]])
        ws.column_dimensions[get_column_letter(j)].width = min(max(maior + 2, 12), LARGURA_MAXIMA)


def _sim_nao(v: bool) -> str:
    return "sim" if v else "não"


COLUNAS_COMPRA = [("grupo", None), ("sku", None), ("descrição", None), ("categoria", None), ("fornecedor", None),
                  ("classe", None), ("data limite do pedido", None), ("chegada prevista", None),
                  ("estoque acaba em", None), ("chega depois da falta", None),
                  ("quantidade (un)", FORMATO_INTEIRO), ("caixas", FORMATO_INTEIRO), ("unidades por caixa", FORMATO_INTEIRO),
                  ("valor", FORMATO_REAIS), ("margem protegida", FORMATO_REAIS), ("motivo", None), ("já aprovada", None)]


def _linha_compra(s: dict) -> list:
    return [ROTULO_GRUPO[s["grupo"]], s["sku"], s["descricao"], s["categoria"], s["fornecedor"], s["classe"],
            s["data_limite"], s["chegada_prevista"], s["data_estoque_acaba"], _sim_nao(s["chega_depois_da_falta"]),
            s["quantidade_unidades"], s["caixas"], s["unidades_por_caixa"], s["valor"], s["margem_protegida"],
            ROTULO_MOTIVO_COMPRA[s["motivo"]["codigo"]], _sim_nao(s["ja_aprovada"])]


def construir(compras: dict, parado: dict) -> bytes:
    """`compras` e `parado` são os resultados SEM filtro de listar_compras e listar_estoque_parado."""
    compras, parado = limpar(compras), limpar(parado)
    wb = Workbook()
    resumo = wb.active
    resumo.title = "Resumo"

    t, tp = compras["totais"], parado["totais"]
    g = t["grupos"]
    linhas = [
        ("Data de referência", compras["data_referencia"], None),
        ("Orçamento de 90 dias", t["orcamento"], FORMATO_REAIS),
        ("Valor usado do orçamento (agora + próximas)", t["valor_usado"], FORMATO_REAIS),
        ("Saldo do orçamento", t["saldo"], FORMATO_REAIS),
        ("Necessidade total de compra", t["necessidade_total"], FORMATO_REAIS),
        ("Margem protegida pelo que cabe no orçamento", t["margem_protegida"], FORMATO_REAIS),
        ("Margem em risco do que ficou de fora", t["margem_em_risco"], FORMATO_REAIS),
        ("Grupo agora: sugestões", g["agora"]["sugestoes"], FORMATO_INTEIRO),
        ("Grupo agora: valor", g["agora"]["valor"], FORMATO_REAIS),
        ("Grupo próximas: sugestões", g["proximas"]["sugestoes"], FORMATO_INTEIRO),
        ("Grupo próximas: valor", g["proximas"]["valor"], FORMATO_REAIS),
        ("Fora do orçamento: sugestões", g["fora_do_orcamento"]["sugestoes"], FORMATO_INTEIRO),
        ("Fora do orçamento: valor", g["fora_do_orcamento"]["valor"], FORMATO_REAIS),
        ("Pedidos em aberto (não consomem o orçamento): valor", compras["pedidos_em_aberto"]["valor"], FORMATO_REAIS),
        ("SKUs de estoque parado", tp["skus_parados"], FORMATO_INTEIRO),
        ("Capital parado", tp["capital_dos_skus_parados"], FORMATO_REAIS),
        ("Custo anual de manter o estoque parado", tp["custo_anual_manter"], FORMATO_REAIS),
        ("Estoque parado: para decidir", tp["decisoes"]["para_decidir"], FORMATO_INTEIRO),
        ("Estoque parado: decididos", tp["decisoes"]["decididos"], FORMATO_INTEIRO),
    ]
    _tabela(resumo, [("indicador", None), ("valor", None)], [[a, b] for a, b, _ in linhas])
    for i, (_, _, formato) in enumerate(linhas, start=2):  # formatos por linha
        c = resumo.cell(row=i, column=2)
        if formato and c.value is not None and not isinstance(c.value, (date, datetime)):
            c.number_format = formato

    por_data = sorted(compras["sugestoes"], key=lambda s: (s["data_limite"], s["sku"]))
    dentro = wb.create_sheet("Dentro do orçamento")
    _tabela(dentro, [("grupo", None)] + COLUNAS_COMPRA[1:],
            [_linha_compra(s) for s in por_data if s["grupo"] != "fora_do_orcamento"])

    fora = wb.create_sheet("Fora do orçamento")
    _tabela(fora, COLUNAS_COMPRA + [("por que ficou de fora", None)],
            [_linha_compra(s) + [ROTULO_MOTIVO_ORCAMENTO.get(s["motivo_orcamento"], "")]
             for s in por_data if s["grupo"] == "fora_do_orcamento"])

    parados = wb.create_sheet("Estoque parado")
    colunas_p = [("situação", None), ("sku", None), ("descrição", None), ("categoria", None), ("fornecedor", None),
                 ("classe", None), ("motivo", None), ("cobertura (dias)", FORMATO_NUMERO),
                 ("estoque (un)", FORMATO_INTEIRO), ("capital", FORMATO_REAIS), ("excedente (un)", FORMATO_NUMERO),
                 ("excedente (R$)", FORMATO_REAIS), ("custo anual de manter", FORMATO_REAIS),
                 ("ação sugerida", None), ("custo unitário", FORMATO_REAIS), ("preço mínimo", FORMATO_REAIS),
                 ("preço mínimo abaixo do custo", None), ("decisão", None), ("observação", None)]
    linhas_p = [["parado", i["sku"], i["descricao"], i["categoria"], i["fornecedor"], i["classe"],
                 ROTULO_MOTIVO_PARADO[i["motivo"]], i["cobertura_dias"], i["estoque_atual"], i["capital"],
                 i["excedente_unidades"], i["excedente_valor"], i["custo_anual_manter"], ROTULO_ACAO[i["acao_sugerida"]],
                 i["custo_unitario"], i["preco_minimo"], _sim_nao(i["abaixo_do_custo"]), ROTULO_DECISAO[i["decisao"]],
                 i["observacao_decisao"]] for i in parado["itens"]]
    linhas_p += [["sem dados para avaliar", i["sku"], i["descricao"], i["categoria"], i["fornecedor"], i["classe"],
                  ROTULO_NAO_AVALIADO[i["motivo"]], None, i["estoque_atual"], i["capital"], None, None, None, None,
                  None, None, None, None, None] for i in parado["nao_avaliados"]]
    _tabela(parados, colunas_p, linhas_p)

    premissas = wb.create_sheet("Premissas")
    textos = [compras["observacao"],
              "Os filtros da tela não valem na planilha: ela traz o plano completo.",
              "Datas no formato DD/MM/AAAA. Valores em reais.",
              "O grupo 'agora' reúne os itens dentro do orçamento cuja data limite do pedido é o primeiro dia do "
              "horizonte; 'próximas' tem data limite posterior; 'fora do orçamento' não coube, qualquer que seja a data.",
              "Estoque parado: um só motivo por SKU (descontinuado com estoque, sem venda há 90 dias ou mais, "
              "estoque para muitos dias). Itens 'sem dados para avaliar' têm estoque, mas a demanda é desconhecida "
              "ou zero."]
    textos += [f"Fator da campanha {f['nome']}: {f['fator']:.3f} ({f['skus_na_conta']} SKUs na conta)"
               + (" - sem histórico: fator 1" if f["sem_historico"] else "") for f in compras["fatores_campanha"]]
    _tabela(premissas, [("premissa", None)], [[x] for x in textos])
    premissas.column_dimensions["A"].width = 120

    saida = io.BytesIO()
    wb.save(saida)
    return saida.getvalue()


def gerar(sessao: Session, escopo: Escopo) -> tuple[bytes, pd.Timestamp]:
    tabelas, parametros = carregar_entradas(sessao, escopo)
    com = servico_compras.calcular_de_tabelas(tabelas, parametros)
    par = servico_parado.calcular_de_tabelas(tabelas, parametros, acoes_repo.listar_acoes(sessao, escopo.espaco_id))
    feitas = aprovadas_do_espaco(sessao, escopo, tabelas, parametros)
    return (construir(listagens.listar_compras(com, tabelas, parametros, aprovadas=feitas),
                      listagens.listar_estoque_parado(par, tabelas)),
            com["data_referencia"])
