"""Rotas (somente leitura) com os dados de exemplo carregados no estoque_teste, uma vez só."""
import io
from datetime import date, datetime

import pytest
from openpyxl import load_workbook

from app.dados.leitor import ARQUIVOS
from app.servicos import carga_dados, compras as servico_compras, listagens, parametros_servico
from scripts.gerar_exemplo import PASTA_PADRAO
from tests.auxiliares_api import FRONTEND, criar_cliente, enviar_exemplo, sem_nan


@pytest.fixture(scope="module")
def cliente(motor_teste):
    c = criar_cliente(motor_teste)
    enviar_exemplo(c)
    return c


@pytest.fixture(scope="module")
def entradas():
    conteudos = {arq: (PASTA_PADRAO / arq).read_bytes() for arq, _ in ARQUIVOS.values()}
    tabelas, erros, _ = carga_dados.processar(conteudos)
    assert erros == []
    return tabelas, parametros_servico.parametros_de_json((PASTA_PADRAO / "parametros.json").read_bytes())


def pegar(cliente, caminho, **params):
    r = cliente.get(caminho, params=params)
    assert r.status_code == 200, r.text
    return sem_nan(r.text)  # falha se houver NaN/Infinity


ROTAS_GET = ["/api/situacao", "/api/parametros", "/api/visao-geral", "/api/compras-sugeridas", "/api/rupturas",
             "/api/rupturas?periodo=historico", "/api/estoque-parado", "/api/skus", "/api/skus/SKU-001",
             "/api/skus/SKU-027?periodo=historico", "/api/simulador", "/api/simulador?nivel=0.975"]


@pytest.mark.parametrize("caminho", ROTAS_GET)
def test_nenhuma_resposta_tem_nan(cliente, caminho):
    r = cliente.get(caminho)
    assert r.status_code == 200
    sem_nan(r.text)


def test_situacao(cliente):
    s = pegar(cliente, "/api/situacao")
    assert s["tem_dados"] and s["tem_parametros"] and s["skus"] == 30 and s["data_referencia"] == "2026-06-30"
    carga = s["ultima_carga"]
    assert [a["arquivo"] for a in carga["arquivos"]] == [a for a, _ in ARQUIVOS.values()]
    assert all(a["linhas_gravadas"] > 0 and a["linhas_lidas"] >= 0 for a in carga["arquivos"])
    assert all({"tipo", "quantidade", "explicacao"} <= set(a) for a in carga["ajustes"])


def test_parametros_ida_e_volta(cliente):
    p = pegar(cliente, "/api/parametros")
    assert p["definidos"] and p["orcamento_90_dias"] == 250000 and p["nivel_servico"] == {"A": 0.98, "B": 0.95, "C": 0.9}
    assert [c["inicio"] for c in p["campanhas"]] == ["2026-08-10", "2026-11-20"]


# ---------------------------------------------------------------- visão geral
def test_visao_geral_partes_do_capital_somam_o_total(cliente):
    v = pegar(cliente, "/api/visao-geral")
    cap = v["capital_em_estoque"]
    assert [p["codigo"] for p in cap["partes"]] == ["giro_normal", "descontinuado_com_estoque", "sem_venda_90_dias",
                                                  "cobertura_acima_do_limite", "nao_avaliado"]
    assert sum(p["capital"] for p in cap["partes"]) == pytest.approx(cap["total"])
    assert all(p["capital"] >= 0 and p["skus"] >= 0 for p in cap["partes"])
    assert "itens_novos" in cap and set(cap["itens_novos"]) == {"skus", "capital"}


def test_visao_geral_bate_com_as_outras_rotas(cliente):
    v = pegar(cliente, "/api/visao-geral")
    c = pegar(cliente, "/api/compras-sugeridas")
    e = pegar(cliente, "/api/estoque-parado")
    r90 = pegar(cliente, "/api/rupturas")
    rh = pegar(cliente, "/api/rupturas", periodo="historico")
    assert v["compras"]["valor_usado"] == pytest.approx(c["totais"]["valor_usado"])
    assert v["compras"]["agora"]["sugestoes"] == c["totais"]["grupos"]["agora"]["sugestoes"]
    assert v["compras"]["agora"]["valor"] == pytest.approx(c["totais"]["grupos"]["agora"]["valor"])
    assert v["estoque_parado"]["capital_parado"] == pytest.approx(e["totais"]["capital_dos_skus_parados"])
    assert v["estoque_parado"]["decididos"] + v["estoque_parado"]["para_decidir"] == e["totais"]["skus_parados"]
    assert v["ruptura"]["ultimos_90_dias"]["skus"] == r90["totais"]["skus"]
    assert v["ruptura"]["historico"]["dias_ruptura"] == rh["totais"]["dias_ruptura"]
    assert v["ruptura"]["historico"]["receita_perdida"] == pytest.approx(rh["totais"]["receita_perdida"])
    assert v["skus_no_ponto_de_pedido"]["quantidade"] >= 0
    assert "ponto de pedido fixo" in v["skus_no_ponto_de_pedido"]["observacao"]
    assert "grupo 'agora'" in v["skus_no_ponto_de_pedido"]["observacao"]


# ---------------------------------------------------------------- compras
def test_cada_sugestao_esta_em_um_so_grupo_e_agora_mais_proximas_e_o_valor_usado(cliente):
    c = pegar(cliente, "/api/compras-sugeridas")
    s = c["sugestoes"]
    assert s and all(x["grupo"] in ("agora", "proximas", "fora_do_orcamento") for x in s)
    g = c["totais"]["grupos"]
    assert sum(g[k]["sugestoes"] for k in g) == len(s) == c["totais"]["sugestoes"]
    usado = sum(x["valor"] for x in s if x["grupo"] != "fora_do_orcamento")
    assert g["agora"]["valor"] + g["proximas"]["valor"] == pytest.approx(usado)
    assert c["totais"]["valor_usado"] == pytest.approx(usado)
    assert c["totais"]["saldo"] == pytest.approx(c["totais"]["orcamento"] - usado)
    assert usado <= c["totais"]["orcamento"] + 1e-6
    primeiro = date.fromisoformat(c["data_referencia"]).toordinal() + 1
    for x in s:
        d = date.fromisoformat(x["data_limite"]).toordinal()
        if x["grupo"] == "agora":
            assert d == primeiro
        if x["grupo"] == "proximas":
            assert d > primeiro
        assert (x["motivo_orcamento"] is None) == (x["grupo"] != "fora_do_orcamento")


def test_campos_da_sugestao(cliente):
    s = pegar(cliente, "/api/compras-sugeridas")["sugestoes"]
    campos = {"data_limite", "chegada_prevista", "data_estoque_acaba", "chega_depois_da_falta", "quantidade_unidades",
              "caixas", "unidades_por_caixa", "valor", "margem_protegida", "motivo", "alertas"}
    assert all(campos <= set(x) for x in s)
    caixas = [x for x in s if x["caixas"] is not None]
    assert all(x["unidades_por_caixa"] == 12 and x["caixas"] * 12 == x["quantidade_unidades"] for x in caixas)
    assert all(x["unidades_por_caixa"] is None for x in s if x["caixas"] is None)
    assert all(x["motivo"]["codigo"] in ("ponto_de_pedido", "reforco_estoque_seguranca") for x in s)
    for x in s:
        if x["data_estoque_acaba"] is None:
            assert not x["chega_depois_da_falta"]
        if x["chega_depois_da_falta"]:
            assert x["data_estoque_acaba"] < x["chegada_prevista"]


def test_totais_da_api_batem_com_o_servico(cliente, entradas):
    tabelas, parametros = entradas
    resultado = servico_compras.calcular_de_tabelas(tabelas, parametros)
    c = pegar(cliente, "/api/compras-sugeridas")
    t = resultado["totais"]
    assert c["totais"]["orcamento"] == t["orcamento"]
    assert c["totais"]["valor_usado"] == pytest.approx(t["dentro_do_orcamento"])
    assert c["totais"]["saldo"] == pytest.approx(t["saldo"])
    assert c["totais"]["necessidade_total"] == pytest.approx(t["necessidade_total"])
    assert len(c["sugestoes"]) == t["sugestoes"]


def test_quantidades_datas_e_valores_da_etapa_4_nao_mudam(cliente, entradas):
    tabelas, parametros = entradas
    original = servico_compras.calcular_de_tabelas(tabelas, parametros)["sugestoes"]
    api = pegar(cliente, "/api/compras-sugeridas")["sugestoes"]
    esperado = {(r.sku, str(r.data_pedido.date()), int(r.quantidade_unidades), round(float(r.valor), 2),
                 "fora_do_orcamento" if r.situacao == "fora_do_orcamento" else "dentro")
                for r in original.itertuples()}
    obtido = {(x["sku"], x["data_limite"], x["quantidade_unidades"], round(x["valor"], 2),
               "fora_do_orcamento" if x["grupo"] == "fora_do_orcamento" else "dentro") for x in api}
    assert obtido == esperado


def test_filtro_nao_muda_as_aprovacoes(cliente):
    todas = pegar(cliente, "/api/compras-sugeridas")
    chave = lambda x: (x["sku"], x["data_limite"])
    por_chave = {chave(x): x["grupo"] for x in todas["sugestoes"]}
    for filtro in ({"fornecedor": "F01"}, {"classe": "A"}, {"grupo": "agora"}, {"classe": "B", "fornecedor": "F02"}):
        f = pegar(cliente, "/api/compras-sugeridas", **filtro)
        assert f["sugestoes"], filtro
        assert all(por_chave[chave(x)] == x["grupo"] for x in f["sugestoes"])  # mesmo grupo de antes
        assert f["totais"] == todas["totais"]  # o total geral nunca muda
        assert f["totais_filtro"]["sugestoes"] == len(f["sugestoes"])
        assert f["totais_filtro"]["valor_usado"] == pytest.approx(
            sum(x["valor"] for x in f["sugestoes"] if x["grupo"] != "fora_do_orcamento"))
        assert f["totais_filtro"]["orcamento"] is None


def test_filtros_invalidos_dao_422_no_formato_padrao(cliente):
    for params in ({"grupo": "outro"}, {"classe": "Z"}):
        r = cliente.get("/api/compras-sugeridas", params=params)
        assert r.status_code == 422
        corpo = r.json()
        assert set(corpo) == {"codigo", "mensagem", "detalhes"} and corpo["codigo"] == "entrada_invalida"
        assert corpo["detalhes"][0]["campo"] in ("grupo", "classe")


# ---------------------------------------------------------------- rupturas
def test_rupturas_periodos_e_ordem(cliente):
    r90 = pegar(cliente, "/api/rupturas")
    rh = pegar(cliente, "/api/rupturas", periodo="historico")
    assert r90["periodo"] == "90d" and rh["periodo"] == "historico"
    for r in (r90, rh):
        receitas = [i["receita_perdida"] for i in r["itens"]]
        assert receitas == sorted(receitas, reverse=True) and r["itens"]
        assert r["totais"]["dias_sem_estimativa"] == sum(i["dias_sem_estimativa"] for i in r["itens"])
        assert r["totais"]["receita_perdida"] == pytest.approx(sum(receitas))
        assert "Estimativa" in r["observacao"]
    assert rh["totais"]["dias_ruptura"] > r90["totais"]["dias_ruptura"] > 0
    f = pegar(cliente, "/api/rupturas", classe="A")
    assert all(i["classe"] == "A" for i in f["itens"]) and f["totais"] == r90["totais"]
    assert f["totais_filtro"]["skus"] == len(f["itens"])


# ---------------------------------------------------------------- estoque parado
def test_estoque_parado_estrutura_e_totais(cliente):
    e = pegar(cliente, "/api/estoque-parado")
    assert len(e["itens"]) == e["totais"]["skus_parados"] == 6
    assert e["totais"]["decisoes"] == {"para_decidir": 6, "decididos": 0}
    campos = {"motivo", "cobertura_dias", "capital", "excedente_unidades", "excedente_valor", "custo_anual_manter",
              "acao_sugerida", "preco_minimo", "custo_unitario", "abaixo_do_custo", "decisao"}
    assert all(campos <= set(i) for i in e["itens"])
    assert e["totais"]["capital_dos_skus_parados"] == pytest.approx(sum(i["capital"] for i in e["itens"]))
    assert sum(1 for i in e["itens"] if i["abaixo_do_custo"]) == e["totais"]["skus_preco_minimo_abaixo_do_custo"]
    assert isinstance(e["nao_avaliados"], list)
    assert {i["motivo"] for i in e["itens"]} <= {"descontinuado_com_estoque", "sem_venda_90_dias",
                                                  "cobertura_acima_do_limite"}


def test_estoque_parado_filtros(cliente):
    e = pegar(cliente, "/api/estoque-parado", motivo="descontinuado_com_estoque")
    assert e["itens"] and all(i["motivo"] == "descontinuado_com_estoque" for i in e["itens"])
    assert e["totais_filtro"]["skus_parados"] == len(e["itens"]) and e["totais"]["skus_parados"] == 6
    assert pegar(cliente, "/api/estoque-parado", decisao="decididos")["itens"] == []
    assert len(pegar(cliente, "/api/estoque-parado", decisao="para_decidir")["itens"]) == 6
    assert cliente.get("/api/estoque-parado", params={"decisao": "x"}).status_code == 422


# ---------------------------------------------------------------- SKUs
def test_lista_de_skus(cliente):
    skus = pegar(cliente, "/api/skus")
    assert len(skus) == 30 and skus[0]["sku"] == "SKU-001"
    assert set(skus[0]) == {"sku", "descricao", "marca", "categoria", "fornecedor", "status", "classe"}


def test_detalhe_do_sku_passo_a_passo(cliente):
    d = pegar(cliente, "/api/skus/SKU-001")
    c = d["calculo"]
    assert set(c) == {"abc", "demanda", "lead_time", "estoque_seguranca", "ponto_pedido"}
    dem = c["demanda"]
    ex = dem["dias_excluidos"]
    assert dem["dias_na_janela"] == 90
    assert dem["dias_na_janela"] - dem["dias_validos"] == sum(ex.values())  # cada dia excluído conta uma vez
    assert c["lead_time"]["fonte"] in ("sku", "fornecedor", "sem_dados")
    assert c["ponto_pedido"]["ponto_pedido"] == pytest.approx(
        c["ponto_pedido"]["demanda_diaria"] * c["ponto_pedido"]["lead_time"] + c["ponto_pedido"]["estoque_seguranca"])
    es = c["estoque_seguranca"]
    assert es["estoque_seguranca"] == pytest.approx(es["z"] * (es["parte_demanda"] + es["parte_lead_time"]) ** 0.5)
    serie = d["serie_diaria"]
    assert len(serie) == 90 and serie[-1]["data"] == d["data_referencia"] and d["periodo_serie"] == "90d"
    assert all(set(x) == {"data", "estoque", "origem", "unidades_vendidas", "ruptura", "campanha"} for x in serie)
    sit = d["situacao_estoque"]
    assert sit["estoque_atual"] == serie[-1]["estoque"]
    assert sit["posicao"] == sit["estoque_atual"] + sit["unidades_em_aberto"]


def test_detalhe_do_sku_conta_da_quantidade_antes_e_depois_do_arredondamento(cliente):
    achou = False
    for sku in ("SKU-001", "SKU-002", "SKU-003", "SKU-004", "SKU-005"):
        for s in pegar(cliente, f"/api/skus/{sku}")["sugestoes_compra"]:
            achou = True
            c = s["conta"]
            antes, depois = c["quantidade_antes_do_arredondamento"], c["quantidade_depois_do_arredondamento"]
            assert depois == s["quantidade_unidades"] and depois % c["lote"] == 0 and depois >= max(antes, c["lote"])
            assert antes == pytest.approx(c["demanda_lead_time_mais_revisao"] + c["estoque_seguranca"] - c["posicao"])
            assert c["lote"] == c["pedido_minimo"] * (12 if s["caixas"] is not None else 1)
    assert achou


def test_detalhe_do_sku_marca_os_dias_de_ruptura_e_aceita_historico(cliente):
    rupturas = {i["sku"]: i for i in pegar(cliente, "/api/rupturas", periodo="historico")["itens"]}
    sku = next(iter(rupturas))
    d = pegar(cliente, f"/api/skus/{sku}", periodo="historico")
    assert len(d["serie_diaria"]) > 90
    assert sum(1 for x in d["serie_diaria"] if x["ruptura"]) == rupturas[sku]["dias_ruptura"]
    assert all(x["estoque"] in (0, None) or not x["ruptura"] for x in d["serie_diaria"])


def test_sku_inexistente_da_404_no_formato_padrao(cliente):
    r = cliente.get("/api/skus/NAO-EXISTE")
    assert r.status_code == 404 and r.json()["codigo"] == "sku_nao_encontrado"
    assert set(r.json()) == {"codigo", "mensagem", "detalhes"}


def test_sku_descontinuado_sem_ponto_de_pedido(cliente):
    d = pegar(cliente, "/api/skus/SKU-027")
    assert d["calculo"]["ponto_pedido"]["sem_ponto_porque"] == "descontinuado"
    assert d["sugestoes_compra"] == [] and d["situacao_estoque"]["situacao"] == "parado"


# ---------------------------------------------------------------- simulador
def test_simulador_marca_o_cenario_em_uso_e_as_diferencas(cliente):
    s = pegar(cliente, "/api/simulador")
    em_uso = [c for c in s["cenarios"] if c["em_uso"]]
    assert len(em_uso) == 1 and em_uso[0]["id"] == "por_classe" == s["em_uso"] and em_uso[0]["tipo"] == "por_classe"
    assert em_uso[0]["niveis"] == {"A": 0.98, "B": 0.95, "C": 0.9}
    assert em_uso[0]["total"]["diferenca_vs_em_uso"] == {"capital": 0, "margem_perdida_90d": 0}
    for c in s["cenarios"]:
        t = c["total"]
        assert t["margem_perdida_90d"] == pytest.approx(t["margem_perdida_ano"] * 90 / 365)
        assert t["diferenca_vs_em_uso"]["capital"] == pytest.approx(t["capital"] - em_uso[0]["total"]["capital"])
        assert t["diferenca_vs_em_uso"]["margem_perdida_90d"] == pytest.approx(
            t["margem_perdida_90d"] - em_uso[0]["total"]["margem_perdida_90d"])
    capitais = [c["total"]["capital"] for c in s["cenarios"]]
    assert capitais == sorted(capitais)
    assert s["maior_ganho_liquido"]["id"] in {c["id"] for c in s["cenarios"]}
    assert all({"codigo", "mensagem"} <= set(a) for a in s["avisos"] + s["premissas"])


def test_simulador_nivel_informado_e_invalido(cliente):
    s = pegar(cliente, "/api/simulador", nivel=0.975)
    assert [c["tipo"] for c in s["cenarios"]].count("informado") == 1
    for ruim in ("0.3", "1", "abc"):
        r = cliente.get("/api/simulador", params={"nivel": ruim})
        assert r.status_code == 422 and set(r.json()) == {"codigo", "mensagem", "detalhes"}
    assert cliente.get("/api/simulador", params={"nivel": 0.3}).json()["codigo"] == "nivel_invalido"


# ---------------------------------------------------------------- planilha
def test_planilha_totais_abas_e_formatos(cliente):
    r = cliente.get("/api/compras-sugeridas/planilha")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    assert "attachment" in r.headers["content-disposition"] and r.headers["content-disposition"].endswith('.xlsx"')
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Resumo", "Dentro do orçamento", "Fora do orçamento", "Estoque parado", "Premissas"]

    c = pegar(cliente, "/api/compras-sugeridas")
    resumo = {row[0].value: row[1].value for row in wb["Resumo"].iter_rows(min_row=2)}
    assert resumo["Orçamento de 90 dias"] == c["totais"]["orcamento"]
    assert resumo["Valor usado do orçamento (agora + próximas)"] == pytest.approx(c["totais"]["valor_usado"])
    assert resumo["Saldo do orçamento"] == pytest.approx(c["totais"]["saldo"])

    aprov = wb["Dentro do orçamento"]
    cab = [x.value for x in aprov[1]]
    assert cab[0] == "grupo" and aprov.freeze_panes == "A2" and aprov.auto_filter.ref
    assert aprov["A1"].font.bold
    linhas = list(aprov.iter_rows(min_row=2, values_only=True))
    assert len(linhas) == c["totais"]["grupos"]["agora"]["sugestoes"] + c["totais"]["grupos"]["proximas"]["sugestoes"]
    assert {l[0] for l in linhas} <= {"agora", "próximas"}
    valor = cab.index("valor")
    assert sum(l[valor] for l in linhas) == pytest.approx(c["totais"]["valor_usado"])
    celula_data = aprov.cell(row=2, column=cab.index("data limite do pedido") + 1)
    assert isinstance(celula_data.value, (date, datetime)) and celula_data.number_format == "DD/MM/YYYY"
    assert "R$" in aprov.cell(row=2, column=valor + 1).number_format

    fora = list(wb["Fora do orçamento"].iter_rows(min_row=2, values_only=True))
    assert len(fora) == c["totais"]["grupos"]["fora_do_orcamento"]["sugestoes"]
    parados = list(wb["Estoque parado"].iter_rows(min_row=2, values_only=True))
    assert len(parados) >= 6
    e = pegar(cliente, "/api/estoque-parado")
    assert [l[0] for l in parados] == ["parado"] * len(e["itens"]) + ["sem dados para avaliar"] * len(e["nao_avaliados"])
    motivos = [l[6] for l in parados]
    assert motivos.count("Estoque para muitos dias") == sum(
        i["motivo"] == "cobertura_acima_do_limite" for i in e["itens"]) > 0
    premissas = " ".join(l[0] for l in wb["Premissas"].iter_rows(min_row=2, values_only=True))
    assert "estoque para muitos dias" in premissas and "'sem dados para avaliar'" in premissas
    assert not {"Cobertura alta", "não avaliado"} & {c for l in parados for c in l}


# ---------------------------------------------------------------- erros e CORS
def test_erros_automaticos_seguem_o_formato_padrao(cliente):
    for r in (cliente.get("/api/nao-existe"), cliente.post("/api/situacao"), cliente.get("/api/rupturas?periodo=x")):
        assert r.status_code in (404, 405, 422)
        assert set(r.json()) == {"codigo", "mensagem", "detalhes"}
    assert cliente.get("/api/nao-existe").json()["codigo"] == "nao_encontrado"
    assert cliente.post("/api/situacao").json()["codigo"] == "metodo_nao_permitido"


def test_cors_so_para_o_endereco_do_frontend(cliente):
    ok = cliente.get("/api/situacao", headers={"Origin": FRONTEND})
    assert ok.headers.get("access-control-allow-origin") == FRONTEND
    assert "access-control-allow-credentials" not in ok.headers
    outro = cliente.get("/api/situacao", headers={"Origin": "http://outro.exemplo"})
    assert "access-control-allow-origin" not in outro.headers
    pre = cliente.options("/api/parametros", headers={"Origin": FRONTEND, "Access-Control-Request-Method": "PUT"})
    assert pre.status_code == 200 and "PUT" in pre.headers["access-control-allow-methods"]
    assert "DELETE" in pre.headers["access-control-allow-methods"]
    assert "PATCH" not in pre.headers["access-control-allow-methods"]
