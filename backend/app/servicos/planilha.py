"""Planilha .xlsx do plano de compras. Usa os MESMOS objetos de resultado da API (totais idênticos).

Cuidados: datas são datas de verdade (formato DD/MM/AAAA); dinheiro em R$; texto que começa com
= + - @ | (mesmo depois de espaços), tabulação ou retorno
de linha é gravado como TEXTO (nunca vira fórmula)."""
import io
from collections import Counter
from datetime import date, datetime

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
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
PEDIR_AGORA, PROGRAMAR, JA_APROVADA = "Pedir agora", "Programar", "Já aprovada"
COR_CABECALHO, COR_PEDIR_AGORA = "305496", "FFD966"
NOTA_REPETIDOS = ('O mesmo produto pode aparecer mais de uma vez: são compras em datas diferentes, '
                  'numeradas em "Compra nº".')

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


def _em_reais(valor: float) -> str:
    """Para as frases do Resumo: R$ 1.234,56."""
    return "R$ " + f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))


def _compras_em_texto(quantas: int) -> str:
    return "1 compra" if quantas == 1 else f"{quantas} compras"


def _largura_do_texto(valor, formato: str | None) -> int:
    """Quantos caracteres a célula mostra."""
    if valor is None:
        return 0
    if isinstance(valor, (date, datetime)) or (formato == FORMATO_DATA):
        return len(FORMATO_DATA)
    if isinstance(valor, (int, float)) and formato == FORMATO_REAIS:
        return len(_em_reais(valor))
    if isinstance(valor, float) and formato == FORMATO_NUMERO:
        return len(f"{valor:,.2f}")
    return len(str(valor))


def _cabecalho(ws, linha: int, titulos: list[str]):
    for j, titulo in enumerate(titulos, start=1):
        c = ws.cell(row=linha, column=j, value=titulo)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=COR_CABECALHO)


def _tabela(ws, colunas: list[tuple[str, str | None]], linhas: list[list], nota: str | None = None,
            somar: str | None = None):
    """colunas: [(título, formato)]. Cabeçalho em negrito e com cor, congelado, com filtro e larguras.
    `nota` ocupa uma linha acima do cabeçalho. `somar` é o título da coluna totalizada no fim; uma linha
    em branco separa o total, para ele ficar fora do filtro."""
    topo = 1
    if nota:
        ws.cell(row=1, column=1, value=nota).font = Font(italic=True)
        topo = 2
    titulos = [t for t, _ in colunas]
    _cabecalho(ws, topo, titulos)
    for i, linha in enumerate(linhas, start=topo + 1):
        for j, valor in enumerate(linha, start=1):
            _escrever(ws, i, j, valor, colunas[j - 1][1])
    ws.freeze_panes = f"A{topo + 1}"
    ultima = topo + len(linhas)
    if linhas:
        ws.auto_filter.ref = f"A{topo}:{get_column_letter(len(colunas))}{ultima}"
    total = None
    if somar:
        j = titulos.index(somar)
        total = sum(linha[j] for linha in linhas)
        _escrever(ws, ultima + 2, 1, "Total").font = Font(bold=True)
        _escrever(ws, ultima + 2, j + 1, total, colunas[j][1]).font = Font(bold=True)
    for j, (titulo, formato) in enumerate(colunas, start=1):
        maior = max([len(titulo)] + [_largura_do_texto(l[j - 1], formato) for l in linhas])
        if total is not None and titulo == somar:
            maior = max(maior, _largura_do_texto(total, formato))
        ws.column_dimensions[get_column_letter(j)].width = min(max(maior + 3, 12), LARGURA_MAXIMA)


def _sim_nao(v: bool) -> str:
    return "sim" if v else "não"


def _situacao(s: dict) -> str:
    if s["ja_aprovada"]:
        return JA_APROVADA
    return PEDIR_AGORA if s["grupo"] == "agora" else PROGRAMAR


def _resumo(ws, compras: dict, parado: dict):
    """Frases com os números, tabela por fornecedor e os demais indicadores. O que já foi aprovado não
    entra em "pedir agora" nem em "programar": aparece à parte."""
    t, tp = compras["totais"], parado["totais"]
    fora = t["grupos"]["fora_do_orcamento"]
    por_situacao = {nome: [] for nome in (PEDIR_AGORA, PROGRAMAR, JA_APROVADA)}
    for s in compras["sugestoes"]:
        if s["grupo"] != "fora_do_orcamento":
            por_situacao[_situacao(s)].append(s)
    valor = {nome: sum(s["valor"] for s in itens) for nome, itens in por_situacao.items()}
    quantas = {nome: len(itens) for nome, itens in por_situacao.items()}

    frases = [
        f"Peça agora {_em_reais(valor[PEDIR_AGORA])} ({_compras_em_texto(quantas[PEDIR_AGORA])})."
        if quantas[PEDIR_AGORA] else "Não há nada para pedir agora.",
        f"Programe {_em_reais(valor[PROGRAMAR])} ({_compras_em_texto(quantas[PROGRAMAR])}) para datas futuras."
        if quantas[PROGRAMAR] else "Não há compras para programar.",
        f"Do orçamento de {_em_reais(t['orcamento'])} para 90 dias, sobram {_em_reais(t['saldo'])}"
        + (f", já descontados {_em_reais(valor[JA_APROVADA])} em compras aprovadas." if quantas[JA_APROVADA] else "."),
        f"Ficaram de fora do orçamento {_em_reais(fora['valor'])} ({_compras_em_texto(fora['sugestoes'])})."
        if fora["sugestoes"] else "Nenhuma compra ficou de fora do orçamento.",
    ]
    for coluna, largura in zip("ABCD", (58, 18, 18, 18)):
        ws.column_dimensions[coluna].width = largura
    for i, frase in enumerate(frases, start=1):
        ws.merge_cells(start_row=i, start_column=1, end_row=i, end_column=4)
        c = ws.cell(row=i, column=1, value=frase)
        c.font = Font(size=12)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[i].height = 32 if len(frase) > 90 else 17

    linha = len(frases) + 2
    _cabecalho(ws, linha, ["Fornecedor", PEDIR_AGORA, PROGRAMAR, "Total"])
    fornecedores = {}
    for nome in (PEDIR_AGORA, PROGRAMAR):
        for s in por_situacao[nome]:
            soma = fornecedores.setdefault(s["fornecedor"], {PEDIR_AGORA: 0.0, PROGRAMAR: 0.0})
            soma[nome] += s["valor"]
    tabela = [[f, v[PEDIR_AGORA], v[PROGRAMAR], v[PEDIR_AGORA] + v[PROGRAMAR]]
              for f, v in sorted(fornecedores.items())]
    tabela.append(["Total geral", valor[PEDIR_AGORA], valor[PROGRAMAR], valor[PEDIR_AGORA] + valor[PROGRAMAR]])
    for registro in tabela:
        linha += 1
        for j, celula in enumerate(registro, start=1):
            _escrever(ws, linha, j, celula, FORMATO_REAIS)
    for j in range(1, 5):
        ws.cell(row=linha, column=j).font = Font(bold=True)
    if quantas[JA_APROVADA]:
        linha += 1
        _escrever(ws, linha, 1, "Já aprovadas (não somam na tabela acima)")
        _escrever(ws, linha, 4, valor[JA_APROVADA], FORMATO_REAIS)

    indicadores = [
        ("Data de referência", compras["data_referencia"], None),
        ("Orçamento de 90 dias", t["orcamento"], FORMATO_REAIS),
        ("Compras que cabem no orçamento", t["valor_usado"], FORMATO_REAIS),
        ("Sobra do orçamento", t["saldo"], FORMATO_REAIS),
        ("Quanto custaria comprar tudo", t["necessidade_total"], FORMATO_REAIS),
        ("Margem que essas compras evitam perder", t["margem_protegida"], FORMATO_REAIS),
        ("Margem que pode ser perdida com o que ficou de fora", t["margem_em_risco"], FORMATO_REAIS),
        ("Compras para pedir agora", quantas[PEDIR_AGORA], FORMATO_INTEIRO),
        ("Compras para programar", quantas[PROGRAMAR], FORMATO_INTEIRO),
        ("Compras já aprovadas", quantas[JA_APROVADA], FORMATO_INTEIRO),
        ("Compras fora do orçamento", fora["sugestoes"], FORMATO_INTEIRO),
        ("Pedidos a caminho (não usam o orçamento)", compras["pedidos_em_aberto"]["valor"],
         FORMATO_REAIS),
        ("Produtos com estoque parado", tp["skus_parados"], FORMATO_INTEIRO),
        ("Capital parado nesses produtos", tp["capital_dos_skus_parados"], FORMATO_REAIS),
        ("Custo por ano para manter o estoque parado", tp["custo_anual_manter"], FORMATO_REAIS),
        ("Produtos parados aguardando decisão", tp["decisoes"]["para_decidir"], FORMATO_INTEIRO),
        ("Produtos parados já decididos", tp["decisoes"]["decididos"], FORMATO_INTEIRO),
    ]
    if compras["pedidos_aprovados_antes_da_mudanca"]:  # sem isto, daria para pedir a mesma coisa de novo
        indicadores.append(("Pedidos aprovados antes de os dados mudarem (não marcados nas compras)",
                            compras["pedidos_aprovados_antes_da_mudanca"], FORMATO_INTEIRO))
    linha += 2
    _cabecalho(ws, linha, ["Outros indicadores", "Valor"])
    for nome, conteudo, formato in indicadores:
        linha += 1
        _escrever(ws, linha, 1, nome).alignment = Alignment(wrap_text=True, vertical="top")
        _escrever(ws, linha, 2, conteudo, formato)
        if len(nome) > 58:
            ws.row_dimensions[linha].height = 32


def _o_que_comprar(ws, sugestoes: list[dict]):
    vezes = Counter(s["sku"] for s in sugestoes)
    vista = Counter()
    linhas = []
    for s in sugestoes:
        vista[s["sku"]] += 1
        ordem = f"{vista[s['sku']]} de {vezes[s['sku']]}" if vezes[s["sku"]] > 1 else None
        linhas.append([s["data_limite"], _situacao(s), s["descricao"], s["sku"], s["fornecedor"],
                       s["quantidade_unidades"], s["caixas"], s["valor"], s["chegada_prevista"],
                       s["data_estoque_acaba"], ordem])
    _tabela(ws, [("Quando pedir", None), ("Situação", None), ("Produto", None), ("Código", None),
                 ("Fornecedor", None), ("Quantidade", FORMATO_INTEIRO), ("Caixas", FORMATO_INTEIRO),
                 ("Valor", FORMATO_REAIS), ("Chega em", None), ("Estoque acaba em", None), ("Compra nº", None)],
            linhas, nota=NOTA_REPETIDOS, somar="Valor")
    for i, linha in enumerate(linhas, start=3):
        if linha[1] == PEDIR_AGORA:
            c = ws.cell(row=i, column=2)
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor=COR_PEDIR_AGORA)


def _fora_do_orcamento(ws, sugestoes: list[dict]):
    _tabela(ws, [("Produto", None), ("Código", None), ("Fornecedor", None), ("Quando pediria", None),
                 ("Quantidade", FORMATO_INTEIRO), ("Valor", FORMATO_REAIS), ("Por que ficou de fora", None)],
            [[s["descricao"], s["sku"], s["fornecedor"], s["data_limite"], s["quantidade_unidades"], s["valor"],
              ROTULO_MOTIVO_ORCAMENTO.get(s["motivo_orcamento"])] for s in sugestoes], somar="Valor")


def _estoque_parado(ws, parado: dict):
    colunas = [("Produto", None), ("Código", None), ("Motivo", None), ("Capital parado", FORMATO_REAIS),
               ("Excedente", FORMATO_REAIS), ("Ação sugerida", None), ("Decisão", None), ("Situação", None),
               ("Categoria", None), ("Fornecedor", None), ("Classe", None), ("Cobertura (dias)", FORMATO_NUMERO),
               ("Estoque (un)", FORMATO_INTEIRO), ("Excedente (un)", FORMATO_NUMERO),
               ("Custo anual de manter", FORMATO_REAIS), ("Custo unitário", FORMATO_REAIS),
               ("Preço mínimo", FORMATO_REAIS), ("Preço mínimo abaixo do custo", None), ("Observação", None),
               ("Capital sem avaliação", FORMATO_REAIS)]
    linhas = [[i["descricao"], i["sku"], ROTULO_MOTIVO_PARADO[i["motivo"]], i["capital"], i["excedente_valor"],
               ROTULO_ACAO[i["acao_sugerida"]], ROTULO_DECISAO[i["decisao"]], "Parado", i["categoria"],
               i["fornecedor"], i["classe"], i["cobertura_dias"], i["estoque_atual"], i["excedente_unidades"],
               i["custo_anual_manter"], i["custo_unitario"], i["preco_minimo"], _sim_nao(i["abaixo_do_custo"]),
               i["observacao_decisao"], None] for i in parado["itens"]]
    # sem dados para avaliar não é capital parado: o valor fica em coluna própria, para a soma bater com o total
    linhas += [[i["descricao"], i["sku"], ROTULO_NAO_AVALIADO[i["motivo"]], None, None, None, None,
                "Sem dados para avaliar", i["categoria"], i["fornecedor"], i["classe"], None, i["estoque_atual"],
                None, None, None, None, None, None, i["capital"]] for i in parado["nao_avaliados"]]
    _tabela(ws, colunas, linhas)


def _como_foi_calculado(ws, compras: dict):
    textos = [
        "A conta olha os próximos 90 dias a partir da data de referência.",
        "Ela supõe que todas as compras sugeridas serão feitas.",
        "O orçamento vai primeiro para as compras que evitam perder mais margem por real gasto.",
        "Margem protegida é a margem que a compra evita perder.",
        '"Pedir agora": o pedido deve sair no primeiro dia do período.',
        '"Programar": o pedido pode sair depois, na data indicada.',
        '"Já aprovada": a compra está em um pedido aprovado. Não peça de novo.',
        "Pedidos a caminho (feitos e ainda não recebidos) não usam o orçamento.",
        '"Estoque acaba em" é só um aviso. A data não conta a própria compra.',
        "Estoque parado tem um motivo por produto: descontinuado, sem venda há 90 dias ou estoque para muitos dias.",
        '"Sem dados para avaliar": há estoque, mas a demanda é desconhecida ou zero.',
        "Quantidades em unidades. Datas em DD/MM/AAAA. Valores em reais.",
        "A planilha traz o plano completo. Os filtros da tela não valem aqui.",
    ]
    textos += [f"Campanha {f['nome']}: a demanda é multiplicada por {f['fator']:.3f}".replace(".", ",")
               + f" ({f['skus_na_conta']} produtos na conta)."
               + (" Sem histórico, o fator é 1." if f["sem_historico"] else "") for f in compras["fatores_campanha"]]
    _tabela(ws, [("Como foi calculado", None)], [[x] for x in textos])
    ws.column_dimensions["A"].width = 110
    for i in range(2, len(textos) + 2):
        ws.cell(row=i, column=1).alignment = Alignment(wrap_text=True, vertical="top")


COLUNAS_COMPRA = [("Grupo", None), ("SKU", None), ("Descrição", None), ("Categoria", None), ("Fornecedor", None),
                  ("Classe", None), ("Data limite do pedido", None), ("Chegada prevista", None),
                  ("Estoque acaba em", None), ("Chega depois da falta", None),
                  ("Quantidade (un)", FORMATO_INTEIRO), ("Caixas", FORMATO_INTEIRO),
                  ("Unidades por caixa", FORMATO_INTEIRO), ("Valor", FORMATO_REAIS),
                  ("Margem protegida", FORMATO_REAIS), ("Motivo", None), ("Já aprovada", None),
                  ("Por que ficou de fora", None)]


def _linha_compra(s: dict) -> list:
    return [ROTULO_GRUPO[s["grupo"]], s["sku"], s["descricao"], s["categoria"], s["fornecedor"], s["classe"],
            s["data_limite"], s["chegada_prevista"], s["data_estoque_acaba"], _sim_nao(s["chega_depois_da_falta"]),
            s["quantidade_unidades"], s["caixas"], s["unidades_por_caixa"], s["valor"], s["margem_protegida"],
            ROTULO_MOTIVO_COMPRA[s["motivo"]["codigo"]], _sim_nao(s["ja_aprovada"]),
            ROTULO_MOTIVO_ORCAMENTO.get(s["motivo_orcamento"])]


def construir(compras: dict, parado: dict) -> bytes:
    """`compras` e `parado` são os resultados SEM filtro de listar_compras e listar_estoque_parado."""
    compras, parado = limpar(compras), limpar(parado)
    por_data = sorted(compras["sugestoes"], key=lambda s: (s["data_limite"], s["sku"]))
    wb = Workbook()
    resumo = wb.active
    resumo.title = "Resumo"
    _resumo(resumo, compras, parado)
    _o_que_comprar(wb.create_sheet("O que comprar"), [s for s in por_data if s["grupo"] != "fora_do_orcamento"])
    _fora_do_orcamento(wb.create_sheet("Fora do orçamento"),
                       [s for s in por_data if s["grupo"] == "fora_do_orcamento"])
    _estoque_parado(wb.create_sheet("Estoque parado"), parado)
    _como_foi_calculado(wb.create_sheet("Como foi calculado"), compras)
    _tabela(wb.create_sheet("Detalhes"), COLUNAS_COMPRA, [_linha_compra(s) for s in por_data])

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
