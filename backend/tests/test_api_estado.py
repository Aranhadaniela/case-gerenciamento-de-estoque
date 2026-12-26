"""Rotas que mudam o banco ou dependem de estado vazio: cada teste começa com o estoque_teste zerado."""
import io
import json

import pytest
from openpyxl import Workbook, load_workbook

from app.dados.leitor import ARQUIVOS
from app.repositorios import carga_repo
from app.servicos import planilha
from scripts.gerar_exemplo import PASTA_PADRAO
from tests.auxiliares import conteudos_validos
from tests.auxiliares_api import arquivos_de_exemplo, criar_cliente, enviar_exemplo, sem_nan


@pytest.fixture
def cliente(motor_teste):
    return criar_cliente(motor_teste)


def arquivos(conteudos: dict) -> dict:
    nomes = {arq: nome for nome, (arq, _) in ARQUIVOS.items()}
    return {nomes[arq]: (arq, dado, "text/csv") for arq, dado in conteudos.items()}


def decidir(cliente, sku, status="decidido", obs=""):
    return cliente.put(f"/api/estoque-parado/{sku}", json={"status": status, "observacao": obs})


def sku_parados(cliente):
    return [i["sku"] for i in cliente.get("/api/estoque-parado").json()["itens"]]


# ---------------------------------------------------------------- estado vazio e 409
def test_sem_cookie_a_situacao_vem_vazia(cliente):
    r = cliente.get("/api/situacao")
    assert r.status_code == 200
    s = r.json()
    assert not s["tem_dados"] and not s["tem_parametros"] and s["skus"] == 0
    assert s["data_referencia"] is None and s["ultima_carga"] is None
    assert s["espaco"] == {"expira_em": None, "expirado": False}


def test_dados_proprios_comecam_sem_parametros(cliente):
    assert cliente.post("/api/dados", files=arquivos_de_exemplo()).status_code == 200
    r = cliente.get("/api/parametros")
    assert r.status_code == 200 and r.json()["definidos"] is False and r.json()["orcamento_90_dias"] is None


@pytest.mark.parametrize("caminho", ["/api/visao-geral", "/api/compras-sugeridas", "/api/compras-sugeridas/planilha",
                                     "/api/rupturas", "/api/estoque-parado", "/api/skus", "/api/skus/X",
                                     "/api/simulador"])
def test_sem_dados_da_409_dados_nao_carregados(cliente, caminho):
    r = cliente.get(caminho)
    assert r.status_code == 409 and r.json()["codigo"] == "dados_nao_carregados"
    assert set(r.json()) == {"codigo", "mensagem", "detalhes"}


def test_com_dados_e_sem_parametros_o_codigo_do_409_e_outro(cliente):
    assert cliente.post("/api/dados", files=arquivos_de_exemplo()).status_code == 200
    assert cliente.get("/api/skus").status_code == 200  # a lista só precisa dos dados
    for caminho in ("/api/visao-geral", "/api/compras-sugeridas", "/api/rupturas", "/api/estoque-parado",
                    "/api/skus/SKU-001", "/api/simulador", "/api/compras-sugeridas/planilha"):
        r = cliente.get(caminho)
        assert r.status_code == 409 and r.json()["codigo"] == "parametros_ausentes", caminho
    s = cliente.get("/api/situacao").json()
    assert s["tem_dados"] and not s["tem_parametros"]


def test_put_parametros_invalido_da_422_sem_gravar(cliente):
    base = json.loads((PASTA_PADRAO / "parametros.json").read_text())
    for ruim in ({"orcamento_90_dias": -1}, {"custo_capital_ano": 1.5}, {"nivel_servico": {"A": 2, "B": 0.9, "C": 0.9}}):
        r = cliente.put("/api/parametros", json=base | ruim)
        assert r.status_code == 422 and r.json()["codigo"] == "entrada_invalida" and r.json()["detalhes"]
        assert "campo" in r.json()["detalhes"][0] and "motivo" in r.json()["detalhes"][0]
    assert cliente.get("/api/parametros").json()["definidos"] is False
    assert cliente.get("/api/situacao").json()["espaco"]["expira_em"] is None  # nenhum espaço foi criado


def test_put_parametros_troca_campanhas(cliente):
    base = json.loads((PASTA_PADRAO / "parametros.json").read_text())
    assert cliente.put("/api/parametros", json=base).status_code == 200
    r = cliente.put("/api/parametros", json=base | {"campanhas": [], "orcamento_90_dias": 1000})
    assert r.status_code == 200 and r.json()["campanhas"] == [] and r.json()["orcamento_90_dias"] == 1000
    assert cliente.get("/api/parametros").json()["campanhas"] == []


# ---------------------------------------------------------------- POST /dados
def test_envio_correto_devolve_o_resumo_da_ultima_carga(cliente):
    r = cliente.post("/api/dados", files=arquivos(conteudos_validos()))
    assert r.status_code == 200
    corpo = r.json()
    assert [a["arquivo"] for a in corpo["arquivos"]] == [a for a, _ in ARQUIVOS.values()]
    assert corpo["carregada_em"]
    assert cliente.get("/api/situacao").json()["ultima_carga"] == corpo


def test_ajustes_automaticos_ficam_na_ultima_carga(cliente):
    c = conteudos_validos(compras=[("P1", "F1", "A", "2025-01-01", "2025-01-03", 2, "cx 12 un")])
    r = cliente.post("/api/dados", files=arquivos(c))
    tipos = {a["tipo"]: a for a in r.json()["ajustes"]}
    assert tipos["compras_em_caixa_convertidas"]["quantidade"] == 1 and tipos["compras_em_caixa_convertidas"]["explicacao"]


def test_erro_de_envio_diz_arquivo_linha_campo_e_como_corrigir(cliente):
    c = conteudos_validos(vendas=[("A", "2025-01-02", 3, "15.00"), ("A", "02/01/2025", "x", "15.00")])
    r = cliente.post("/api/dados", files=arquivos(c))
    assert r.status_code == 422
    corpo = r.json()
    assert set(corpo) == {"codigo", "mensagem", "detalhes"} and corpo["codigo"] == "arquivos_invalidos"
    arqs = {a["arquivo"]: a for a in corpo["detalhes"]}
    assert list(arqs) == [a for a, _ in ARQUIVOS.values()]  # os 5, sempre
    v = arqs["vendas_diarias.csv"]
    assert v["situacao"] == "com_erro" and v["quantidade_erros"] == len(v["erros"]) == 2
    e = {x["campo"]: x for x in v["erros"]}
    assert e["data"]["linha"] == 3 and e["unidades_vendidas"]["linha"] == 3  # o cabeçalho é a linha 1
    assert all(x["motivo"] and x["como_corrigir"] for x in v["erros"])
    assert e["data"]["como_corrigir"] == ("Escreva a data como AAAA-MM-DD, por exemplo 2026-01-31, "
                                          "e confira se ela existe no calendário.")
    assert "02/01/2025" not in r.text  # não repete o valor do dado
    assert all(arqs[n]["situacao"] == "ok" and arqs[n]["erros"] == [] for n in ("skus.csv", "fornecedores.csv"))


def test_arquivo_ausente_e_arquivo_nao_conferido(cliente):
    c = conteudos_validos()
    del c["skus.csv"]
    r = cliente.post("/api/dados", files=arquivos(c))
    arqs = {a["arquivo"]: a for a in r.json()["detalhes"]}
    assert arqs["skus.csv"]["situacao"] == "com_erro"
    ausente = arqs["skus.csv"]["erros"][0]
    assert ausente["linha"] is None and ausente["campo"] is None and ausente["motivo"] == "arquivo ausente"
    assert ausente["como_corrigir"]
    # os que dependem do cadastro de SKUs não puderam ter os vínculos conferidos
    for n in ("vendas_diarias.csv", "estoque_diario.csv", "compras.csv"):
        assert arqs[n]["situacao"] == "nao_conferido" and arqs[n]["erros"] == []
    assert arqs["fornecedores.csv"]["situacao"] == "ok"


def test_muitos_erros_sao_limitados_e_o_total_informado(cliente):
    vendas = [("A", "2025-01-%02d" % (i % 28 + 1), "x", "1.00") for i in range(150)]
    r = cliente.post("/api/dados", files=arquivos(conteudos_validos(vendas=vendas)))
    v = {a["arquivo"]: a for a in r.json()["detalhes"]}["vendas_diarias.csv"]
    assert v["quantidade_erros"] > 100 and len(v["erros"]) == 100
    assert v["erros_omitidos"] == v["quantidade_erros"] - 100


def test_envio_com_erro_nao_altera_o_banco_nem_a_ultima_carga(cliente):
    enviar_exemplo(cliente)
    antes = cliente.get("/api/situacao").json()
    skus_antes = cliente.get("/api/skus").json()
    ruim = {nome: (arq, dado, "text/csv") for nome, (arq, dado, _) in arquivos_de_exemplo().items()}
    ruim["vendas"] = ("vendas_diarias.csv", b"sku,data,unidades_vendidas,receita\nSKU-001,data-ruim,1,1\n", "text/csv")
    assert cliente.post("/api/dados", files=ruim).status_code == 422
    assert cliente.get("/api/situacao").json() == antes
    assert cliente.get("/api/skus").json() == skus_antes


def test_falha_na_gravacao_desfaz_dados_e_registro_da_carga(cliente, monkeypatch):
    cliente.post("/api/dados", files=arquivos(conteudos_validos()))
    antes = cliente.get("/api/situacao").json()

    def quebrar(*a, **k):
        raise RuntimeError("falha no meio")

    monkeypatch.setattr(carga_repo, "gravar_ultima_carga", quebrar)
    c2 = conteudos_validos(skus=[("Z", "m", "d", "c", "ativo", "2.50", "5.00", "F1", "un", 10)],
                           vendas=[], estoque=[("Z", "2025-01-01", 1)], compras=[])
    r = cliente.post("/api/dados", files=arquivos(c2))
    assert r.status_code == 500 and r.json()["codigo"] == "erro_interno" and "falha no meio" not in r.text
    assert cliente.get("/api/situacao").json() == antes  # dados e registro anteriores intactos


def test_arquivo_grande_demais_da_413(cliente, monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    grande = b"sku,data,unidades_vendidas,receita\n" + b"A,2025-01-01,1,1.00\n" * 80_000
    files = arquivos(conteudos_validos()) | {"vendas": ("vendas_diarias.csv", grande, "text/csv")}
    r = cliente.post("/api/dados", files=files)
    assert r.status_code == 413 and r.json()["codigo"] == "arquivo_grande_demais"
    assert r.json()["detalhes"] == {"arquivo": "vendas_diarias.csv", "limite_mb": 1}
    assert cliente.get("/api/situacao").json()["tem_dados"] is False


def test_erro_interno_nao_vaza_detalhes(cliente, monkeypatch):
    from app.servicos import situacao

    def quebrar(*_):
        raise RuntimeError("senha-secreta do banco")

    monkeypatch.setattr(situacao, "obter", quebrar)
    r = cliente.get("/api/situacao")
    assert r.status_code == 500 and r.json()["codigo"] == "erro_interno" and r.json()["detalhes"] is None
    assert "senha-secreta" not in r.text and "Traceback" not in r.text


# ---------------------------------------------------------------- decisões do estoque parado
def test_mudar_o_status_move_o_item_entre_para_decidir_e_decididos(cliente):
    enviar_exemplo(cliente)
    base = cliente.get("/api/estoque-parado").json()
    assert base["totais"]["decisoes"] == {"para_decidir": 6, "decididos": 0}
    sku = base["itens"][0]["sku"]

    r = decidir(cliente, sku, "em_analise", "falar com o fornecedor")
    assert r.status_code == 200 and r.json() == {"sku": sku, "status": "em_analise", "observacao": "falar com o fornecedor"}
    e = cliente.get("/api/estoque-parado", params={"decisao": "para_decidir"}).json()
    assert sku in [i["sku"] for i in e["itens"]] and e["totais"]["decisoes"] == {"para_decidir": 6, "decididos": 0}

    decidir(cliente, sku, "decidido", "liquidar na campanha")
    dec = cliente.get("/api/estoque-parado", params={"decisao": "decididos"}).json()
    par = cliente.get("/api/estoque-parado", params={"decisao": "para_decidir"}).json()
    assert [i["sku"] for i in dec["itens"]] == [sku] and dec["itens"][0]["observacao_decisao"] == "liquidar na campanha"
    assert sku not in [i["sku"] for i in par["itens"]] and len(par["itens"]) == 5
    # com o filtro, as duas quantidades continuam visíveis
    assert dec["totais_filtro"]["decisoes"] == {"para_decidir": 5, "decididos": 1}
    assert par["totais_filtro"]["decisoes"] == {"para_decidir": 5, "decididos": 1}
    assert cliente.get("/api/visao-geral").json()["estoque_parado"]["decididos"] == 1

    decidir(cliente, sku, "pendente")
    assert cliente.get("/api/estoque-parado").json()["totais"]["decisoes"] == {"para_decidir": 6, "decididos": 0}


def test_put_decisao_erros(cliente):
    r = decidir(cliente, "X")
    assert r.status_code == 409 and r.json()["codigo"] == "dados_nao_carregados"
    enviar_exemplo(cliente)
    assert decidir(cliente, "NAO-EXISTE").status_code == 404
    assert decidir(cliente, "NAO-EXISTE").json()["codigo"] == "sku_nao_encontrado"
    r = decidir(cliente, "SKU-001", "feito")
    assert r.status_code == 422 and r.json()["detalhes"][0]["campo"] == "status"
    # qualquer SKU do cadastro, parado ou não, aceita decisão
    assert decidir(cliente, "SKU-001", "em_analise").status_code == 200


def test_reenvio_mantem_decisoes_e_a_do_sku_que_sai_fica_guardada(cliente):
    enviar_exemplo(cliente)
    parados = sku_parados(cliente)
    sai, fica = parados[0], parados[1]
    decidir(cliente, sai, "decidido", "obs-sai")
    decidir(cliente, fica, "em_analise", "obs-fica")

    # reenvia os mesmos arquivos, sem o SKU "sai" em nenhum deles
    novos = {}
    for nome, (arq, dado, tipo) in arquivos_de_exemplo().items():
        linhas = dado.decode().splitlines()
        if "sku" not in linhas[0].split(","):  # fornecedores.csv não tem SKU
            novos[nome] = (arq, dado, tipo)
            continue
        coluna = linhas[0].split(",").index("sku")
        mantidas = [linhas[0]] + [l for l in linhas[1:] if l.split(",")[coluna] != sai]
        novos[nome] = (arq, ("\n".join(mantidas) + "\n").encode(), tipo)
    assert cliente.post("/api/dados", files=novos).status_code == 200

    e = cliente.get("/api/estoque-parado").json()
    por_sku = {i["sku"]: i for i in e["itens"]}
    assert sai not in por_sku and por_sku[fica]["decisao"] == "em_analise" and por_sku[fica]["observacao_decisao"] == "obs-fica"
    assert e["totais"]["decisoes"]["decididos"] == 0  # a decisão do que saiu não conta nos totais
    assert sai not in [s["sku"] for s in cliente.get("/api/skus").json()]

    # o SKU volta: a decisão volta junto
    assert cliente.post("/api/dados", files=arquivos_de_exemplo()).status_code == 200
    de_volta = {i["sku"]: i for i in cliente.get("/api/estoque-parado").json()["itens"]}
    assert de_volta[sai]["decisao"] == "decidido" and de_volta[sai]["observacao_decisao"] == "obs-sai"


# ---------------------------------------------------------------- planilha: texto nunca vira fórmula
def test_texto_que_parece_formula_fica_como_texto():
    compras = {
        "data_referencia": "2026-06-30", "observacao": "=SOMA(A1)", "fatores_campanha": [], "pedidos_em_aberto": {"valor": 0}, "pedidos_aprovados_antes_da_mudanca": 0,
        "totais": {"orcamento": 1.0, "valor_usado": 1.0, "saldo": 0.0, "necessidade_total": 1.0, "margem_protegida": 1.0,
                   "margem_em_risco": 0.0, "grupos": {g: {"sugestoes": 1, "valor": 1.0} for g in
                                                      ("agora", "proximas", "fora_do_orcamento")}},
        "sugestoes": [{"grupo": "agora", "sku": "=1+1", "descricao": "+cmd", "categoria": "-x", "fornecedor": "@a",
                       "classe": "A", "data_limite": "2026-07-01", "chegada_prevista": "2026-07-10",
                       "data_estoque_acaba": None, "chega_depois_da_falta": False, "quantidade_unidades": 5, "caixas": None,
                       "unidades_por_caixa": None, "valor": 1.0, "margem_protegida": 1.0, "motivo_orcamento": None, "ja_aprovada": False,
                       "motivo": {"codigo": "ponto_de_pedido"}}]}
    parado = {"totais": {"skus_parados": 0, "capital_dos_skus_parados": 0.0, "custo_anual_manter": 0.0,
                         "decisoes": {"para_decidir": 0, "decididos": 0}}, "itens": [], "nao_avaliados": []}
    wb = load_workbook(io.BytesIO(planilha.construir(compras, parado)))
    for aba, linha, colunas in (("Detalhes", 2, (2, 3, 4, 5)), ("O que comprar", 3, (4, 3, None, 5))):
        for coluna, texto in zip(colunas, ("=1+1", "+cmd", "-x", "@a")):
            if coluna:
                c = wb[aba].cell(row=linha, column=coluna)
                assert c.value == texto and c.data_type == "s"  # texto, não fórmula
    assert not [c for ws in wb for l in ws.iter_rows() for c in l if c.data_type == "f"]


def test_sem_nan_mesmo_com_poucos_dados(cliente):
    """Dados mínimos: quase tudo é desconhecido (demanda, desvio, lead time). Nada de NaN no JSON."""
    base = json.loads((PASTA_PADRAO / "parametros.json").read_text())
    assert cliente.post("/api/dados", files=arquivos(conteudos_validos())).status_code == 200
    assert cliente.put("/api/parametros", json=base).status_code == 200
    for caminho in ("/api/visao-geral", "/api/compras-sugeridas", "/api/rupturas", "/api/rupturas?periodo=historico",
                    "/api/estoque-parado", "/api/skus", "/api/skus/A", "/api/skus/B", "/api/skus/B?periodo=historico",
                    "/api/simulador", "/api/compras-sugeridas/planilha"):
        r = cliente.get(caminho)
        assert r.status_code == 200, (caminho, r.text)
        if "planilha" not in caminho:
            sem_nan(r.text)
