"""Planilha do plano de compras: os totais são os da API e texto dos CSVs nunca vira fórmula."""
import io
from datetime import date, datetime

import pytest
from openpyxl import load_workbook

from tests.auxiliares import conteudos_validos
from tests.auxiliares_api import arquivos_de_exemplo, criar_cliente, enviar_exemplo, parametros_de_exemplo

ABAS = ["Resumo", "O que comprar", "Fora do orçamento", "Estoque parado", "Como foi calculado", "Detalhes"]


def baixar(cliente):
    r = cliente.get("/api/compras-sugeridas/planilha")
    assert r.status_code == 200, r.text
    return load_workbook(io.BytesIO(r.content))


def tabela(ws, linha_cabecalho: int = 1) -> tuple[list[dict], float | None]:
    """Linhas da tabela (até a primeira linha em branco) e o valor da linha "Total", se houver."""
    titulos = [c.value for c in ws[linha_cabecalho]]
    linhas, total = [], None
    valores = list(ws.iter_rows(min_row=linha_cabecalho + 1, values_only=True))
    for i, linha in enumerate(valores):
        if all(v is None for v in linha):
            resto = valores[i + 1:]
            if resto and resto[0][0] == "Total":
                total = resto[0][titulos.index("Valor")]
            break
        linhas.append(dict(zip(titulos, linha)))
    return linhas, total


def resumo(wb) -> tuple[list[str], dict, dict]:
    """(frases, {fornecedor: (agora, programar, total)}, {rótulo: valor})."""
    ws = wb["Resumo"]
    frases = [ws.cell(row=i, column=1).value for i in range(1, 5)]
    fornecedores, indicadores, parte = {}, {}, None
    for a, b, c, d in ws.iter_rows(min_row=5, max_col=4, values_only=True):
        if a == "Fornecedor":
            parte = fornecedores
        elif a == "Outros indicadores":
            parte = indicadores
        elif a is not None and parte is fornecedores:
            if a.startswith("Já aprovadas"):
                indicadores["Valor já aprovado"] = d
            else:
                fornecedores[a] = (b, c, d)
        elif a is not None and parte is indicadores:
            indicadores[a] = b
    return frases, fornecedores, indicadores


def conferir_totais(cliente):
    """Compara todos os totais da planilha com os da API e devolve (planilha, compras, estoque parado)."""
    wb = baixar(cliente)
    c = cliente.get("/api/compras-sugeridas").json()
    e = cliente.get("/api/estoque-parado").json()
    assert wb.sheetnames == ABAS
    dentro = [s for s in c["sugestoes"] if s["grupo"] != "fora_do_orcamento"]
    fora = [s for s in c["sugestoes"] if s["grupo"] == "fora_do_orcamento"]
    agora = sum(s["valor"] for s in dentro if s["grupo"] == "agora" and not s["ja_aprovada"])
    programar = sum(s["valor"] for s in dentro if s["grupo"] == "proximas" and not s["ja_aprovada"])
    aprovado = sum(s["valor"] for s in dentro if s["ja_aprovada"])

    frases, fornecedores, indicadores = resumo(wb)
    assert all(frases)
    geral = fornecedores.pop("Total geral")
    assert geral == pytest.approx((agora, programar, agora + programar))
    for j in range(3):
        assert sum(v[j] for v in fornecedores.values()) == pytest.approx(geral[j])
    for nome, (a, p, total) in fornecedores.items():
        itens = [s for s in dentro if s["fornecedor"] == nome and not s["ja_aprovada"]]
        assert a + p == pytest.approx(total) == pytest.approx(sum(s["valor"] for s in itens))
    assert indicadores.get("Valor já aprovado", 0) == pytest.approx(aprovado)
    assert agora + programar + aprovado == pytest.approx(c["totais"]["valor_usado"])
    for rotulo, esperado in (
            ("Orçamento de 90 dias", c["totais"]["orcamento"]),
            ("Compras que cabem no orçamento", c["totais"]["valor_usado"]),
            ("Sobra do orçamento", c["totais"]["saldo"]),
            ("Quanto custaria comprar tudo", c["totais"]["necessidade_total"]),
            ("Margem que essas compras evitam perder", c["totais"]["margem_protegida"]),
            ("Margem que pode ser perdida com o que ficou de fora", c["totais"]["margem_em_risco"]),
            ("Capital parado nesses produtos", e["totais"]["capital_dos_skus_parados"])):
        assert indicadores[rotulo] == pytest.approx(esperado), rotulo
    referencia = indicadores["Data de referência"]
    assert referencia.date().isoformat() == c["data_referencia"]

    linhas, total = tabela(wb["O que comprar"], 2)
    assert len(linhas) == len(dentro) and total == pytest.approx(c["totais"]["valor_usado"])
    assert sum(l["Valor"] for l in linhas) == pytest.approx(total)
    for situacao, esperado in (("Pedir agora", agora), ("Programar", programar), ("Já aprovada", aprovado)):
        assert sum(l["Valor"] for l in linhas if l["Situação"] == situacao) == pytest.approx(esperado)

    linhas_fora, total_fora = tabela(wb["Fora do orçamento"])
    assert len(linhas_fora) == len(fora)
    assert total_fora == pytest.approx(c["totais"]["grupos"]["fora_do_orcamento"]["valor"])
    assert sum(l["Valor"] for l in linhas_fora) == pytest.approx(total_fora)

    parados, _ = tabela(wb["Estoque parado"])
    assert len(parados) == len(e["itens"]) + len(e["nao_avaliados"])
    assert sum(l["Capital parado"] or 0 for l in parados) == pytest.approx(e["totais"]["capital_dos_skus_parados"])
    assert sum(l["Excedente"] or 0 for l in parados) == pytest.approx(e["totais"]["excedente_total"])
    detalhes, _ = tabela(wb["Detalhes"])
    assert sum(l["Valor"] for l in detalhes) == pytest.approx(c["totais"]["necessidade_total"])
    return wb, c, e


@pytest.fixture(scope="module")
def cliente(motor_teste):
    c = criar_cliente(motor_teste)
    enviar_exemplo(c)
    return c


def test_totais_colunas_e_formatos(cliente):
    wb, c, _ = conferir_totais(cliente)
    compras = wb["O que comprar"]
    assert "datas diferentes" in compras["A1"].value
    assert [x.value for x in compras[2]] == [
        "Quando pedir", "Situação", "Produto", "Código", "Fornecedor", "Quantidade", "Caixas", "Valor",
        "Chega em", "Estoque acaba em", "Compra nº"]
    assert [x.value for x in wb["Fora do orçamento"][1]] == [
        "Produto", "Código", "Fornecedor", "Quando pediria", "Quantidade", "Valor", "Por que ficou de fora"]
    assert [x.value for x in wb["Estoque parado"][1]][:7] == [
        "Produto", "Código", "Motivo", "Capital parado", "Excedente", "Ação sugerida", "Decisão"]

    linhas, _ = tabela(compras, 2)
    datas = [l["Quando pedir"] for l in linhas]
    assert datas == sorted(datas)
    assert compras.freeze_panes == "A3"
    assert compras.auto_filter.ref == f"A2:K{len(linhas) + 2}"  # o total fica fora do filtro
    assert compras["A3"].number_format == "DD/MM/YYYY" and isinstance(compras["A3"].value, (date, datetime))
    assert "R$" in compras["H3"].number_format
    for i, linha in enumerate(linhas, start=3):
        assert (compras.cell(row=i, column=2).fill.fill_type == "solid") == (linha["Situação"] == "Pedir agora")

    por_produto = {}
    for linha in linhas:
        por_produto.setdefault(linha["Código"], []).append(linha["Compra nº"])
    assert any(len(v) > 1 for v in por_produto.values())
    for numeros in por_produto.values():
        n = len(numeros)
        assert numeros == ([None] if n == 1 else [f"{i} de {n}" for i in range(1, n + 1)])
    for aba in ABAS[1:]:
        assert wb[aba].freeze_panes and wb[aba].auto_filter.ref


def test_sem_nenhuma_compra(motor_teste):
    c = criar_cliente(motor_teste)
    conteudos = conteudos_validos(estoque=[("A", "2025-01-01", 100000), ("A", "2025-01-02", 100000)])
    nomes = {arq: nome for nome, (arq, _, _) in arquivos_de_exemplo().items()}
    envio = {nomes[arq]: (arq, dado, "text/csv") for arq, dado in conteudos.items()}
    assert c.post("/api/dados", files=envio).status_code == 200
    assert c.put("/api/parametros", json=parametros_de_exemplo()).status_code == 200

    wb, compras, _ = conferir_totais(c)
    assert compras["sugestoes"] == []
    frases, fornecedores, indicadores = resumo(wb)
    assert frases[0] == "Não há nada para pedir agora." and frases[1] == "Não há compras para programar."
    assert frases[3] == "Nenhuma compra ficou de fora do orçamento."
    assert list(fornecedores) == ["Total geral"] and indicadores["Sobra do orçamento"] == 250000


def test_texto_dos_csvs_que_comeca_com_igual_nao_vira_formula(motor_teste):
    envio = arquivos_de_exemplo()
    for nome, (arq, dado, tipo) in envio.items():
        texto = dado.decode().replace("F01", "=F01").replace("Produto fictício", "=1+1 Produto")
        envio[nome] = (arq, texto.encode(), tipo)
    c = criar_cliente(motor_teste)
    enviar_exemplo(c, envio)

    wb, _, _ = conferir_totais(c)
    assert "=F01" in resumo(wb)[1]
    celulas = [x for ws in wb for linha in ws.iter_rows() for x in linha]
    assert not [x.coordinate for x in celulas if x.data_type == "f"]
    assert any(str(x.value).startswith("=1+1 Produto") for x in wb["O que comprar"]["C"])
