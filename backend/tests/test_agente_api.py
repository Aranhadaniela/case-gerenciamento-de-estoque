"""Rotas do agente no estoque_teste: gravação, marca de "em andamento", assinatura e decisões.
Modelo falso e dados fictícios."""
import json
import threading
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.banco import criar_fabrica_sessoes
from app.modelos import (EspacoModelo, ItemRascunhoModelo, RascunhoPedidoModelo, RodadaAgenteModelo,
                         TravaModelo, UsoAgenteModelo)
from app.repositorios import espaco_repo
from app.rotas.agente import obter_cliente_ia
from app.servicos import agente as servico
from scripts.gerar_exemplo import PASTA_PADRAO
from tests.auxiliares_api import (CONFIRMA, configurar, criar_cliente, enviar_exemplo, outro_visitante,
                                   sem_nan)
from tests.banco_de_teste import apagar_foto, guardar, restaurar
from tests.test_planilha import conferir_totais, tabela
from tests.modelo_falso import (ModeloFalso, agora_e_concluir, chamada, comparar, concluir,
                                 posicao, rascunho)

AGORA, AGORA_2 = "SKU-015#1", "SKU-015#2"


@pytest.fixture(scope="module")
def visitante_com_dados(motor_teste):
    """Envia os dados de exemplo uma vez; cada teste restaura essa cópia."""
    c = criar_cliente(motor_teste)
    enviar_exemplo(c)
    guardar(motor_teste, "foto_agente")
    yield c.cookies["espaco"]
    apagar_foto(motor_teste, "foto_agente")


@pytest.fixture
def cliente(motor_teste, visitante_com_dados):
    """Um visitante com dados e parâmetros, em um app com o envio à IA liberado."""
    c = criar_cliente(motor_teste)
    restaurar(motor_teste, "foto_agente")
    c.cookies.set("espaco", visitante_com_dados)
    configurar(c, ia_permitir_dados_proprios=True)
    return c


def espaco_do(cliente, banco) -> int:
    with banco() as s:
        return s.scalar(select(EspacoModelo.id))


@pytest.fixture
def banco(motor_teste):
    return criar_fabrica_sessoes(motor_teste)


def modelo(cliente, *respostas, **opcoes) -> ModeloFalso:
    falso = ModeloFalso(*respostas, **opcoes)
    cliente.app.dependency_overrides[obter_cliente_ia] = lambda: falso.cliente
    return falso


def parametros(**troca):
    return json.loads((PASTA_PADRAO / "parametros.json").read_text()) | troca


def contar(banco, tabela=RodadaAgenteModelo):
    with banco() as s:
        return s.scalar(select(func.count()).select_from(tabela))


def rodar(cliente, status=200, codigo=None):
    r = cliente.post("/api/agente/rodadas", json=CONFIRMA)
    assert r.status_code == status, r.text
    if codigo:
        assert r.json()["codigo"] == codigo
    return sem_nan(r.text)


def decidir(cliente, rascunho_id, status, http=200, codigo=None):
    r = cliente.put(f"/api/agente/rascunhos/{rascunho_id}", json={"status": status})
    assert r.status_code == http, r.text
    if codigo:
        assert r.json()["codigo"] == codigo
    return r.json()


def nada_gravado(banco):
    assert [contar(banco, t) for t in (RodadaAgenteModelo, RascunhoPedidoModelo, ItemRascunhoModelo,
                                      TravaModelo)] == [0, 0, 0, 0]


# ------------------------------------------------------------------ rodada

def test_rodada_completa_aprovar_e_copiar_a_mensagem(cliente, banco):
    assert cliente.get("/api/agente/rodadas/ultima").json() is None
    rodada = rodar(cliente)
    assert rodada == cliente.get("/api/agente/rodadas/ultima").json()
    assert rodada["status"] == "concluida" and rodada["modelo"] == "modelo-falso" and rodada["chamadas"] == 2
    assert [p["ferramenta"] for p in rodada["passos"]] == ["comparar_niveis_servico", "criar_rascunho",
                                                           "recomendar_nivel", "concluir"]
    assert rodada["recomendacao"]["em_uso"]
    (d,) = rodada["rascunhos"]
    assert d["status"] == "pendente" and d["valor_total"] == pytest.approx(13482.0)
    assert d["itens"][0]["id"] == AGORA and d["nome_fornecedor"] == "Fornecedor Alfa"
    with banco() as s:
        assert len(s.get(RodadaAgenteModelo, rodada["id"]).assinatura) == 64
    assert contar(banco, TravaModelo) == 0

    texto = cliente.get(f"/api/agente/rascunhos/{d['id']}/mensagem").json()["texto"]
    for trecho in ("Fornecedor Alfa (F01)", "SKU-015", "Produto fictício 15", "180 un", "01/07/2026", "08/07/2026"):
        assert trecho in texto
    aprovado = decidir(cliente, d["id"], "aprovado")
    assert aprovado["status"] == "aprovado" and aprovado["decidido_em"]


def test_nova_rodada_substitui_so_os_pendentes(cliente):
    primeiro = rodar(cliente)["rascunhos"][0]["id"]
    segundo = rodar(cliente)["rascunhos"][0]["id"]
    decidir(cliente, primeiro, "aprovado", 409, "rascunho_indisponivel")
    r = cliente.get(f"/api/agente/rascunhos/{primeiro}/mensagem")
    assert r.status_code == 409 and r.json()["codigo"] == "rascunho_indisponivel"

    decidir(cliente, segundo, "aprovado")
    terceira = rodar(cliente)  # a compra aprovada não é exigida nem entra de novo
    assert terceira["rascunhos"] == [] and terceira["ja_aprovadas"] == [AGORA]
    assert cliente.get(f"/api/agente/rascunhos/{segundo}/mensagem").status_code == 200

    decidir(cliente, segundo, "descartado")  # desfazer
    decidir(cliente, segundo, "aprovado", 409, "rascunho_indisponivel")
    assert rodar(cliente)["rascunhos"][0]["itens"][0]["id"] == AGORA


def test_incompleta_sem_rascunho_nao_mexe_nos_anteriores(cliente):
    anterior = rodar(cliente)["rascunhos"][0]["id"]
    modelo(cliente, [chamada("listar_compras")])
    rodada = rodar(cliente)
    assert rodada["status"] == "incompleta" and rodada["chamadas"] == 6 and "limite" in rodada["explicacao"]
    assert rodada["rascunhos"] == [] and rodada["resumo"] is None
    assert [d["id"] for d in rodada["pendentes_anteriores"]] == [anterior]
    decidir(cliente, anterior, "aprovado")


def test_chamadas_esgotadas_gravam_o_rascunho_e_substituem_so_o_repetido(cliente):
    repetido = rodar(cliente)["rascunhos"][0]["id"]  # tem a compra de agora
    modelo(cliente, [rascunho("F01", [AGORA])], [chamada("listar_compras")])
    rodada = rodar(cliente)
    assert rodada["status"] == "incompleta" and "foram guardados" in rodada["explicacao"]
    (novo,) = rodada["rascunhos"]
    assert novo["status"] == "pendente" and rodada["pendentes_anteriores"] == []
    decidir(cliente, repetido, "aprovado", 409, "rascunho_indisponivel")

    # outra rodada que não termina, sem compra em comum: os dois pendentes ficam
    modelo(cliente, [chamada("segurar_sugestao", id=AGORA, motivo="Depois."), rascunho("F01", ["SKU-017#1"])],
           [chamada("listar_compras")])
    terceira = rodar(cliente)
    assert [d["id"] for d in terceira["pendentes_anteriores"]] == [novo["id"]] and len(terceira["rascunhos"]) == 1
    assert terceira["seguradas"][0]["id"] == AGORA
    decidir(cliente, novo["id"], "aprovado")


@pytest.mark.parametrize("respostas,opcoes,http,codigo", [
    ((429,), {}, 429, "ia_limite_atingido"),
    (([rascunho("F01", [AGORA])], 429), {}, 429, "ia_limite_atingido"),  # no meio da rodada
    ((503,), {}, 502, "ia_indisponivel"),
    ((), {"chave": None}, 503, "ia_nao_configurada"),
])
def test_erro_do_provedor_nao_grava_nada(cliente, banco, respostas, opcoes, http, codigo):
    modelo(cliente, *respostas, **opcoes)
    rodar(cliente, http, codigo)
    nada_gravado(banco)


def test_falha_na_gravacao_desfaz_tudo(cliente, banco, monkeypatch):
    monkeypatch.setattr(servico, "ItemRascunhoModelo", lambda **_: (_ for _ in ()).throw(RuntimeError("x")))
    rodar(cliente, 500, "erro_interno")
    nada_gravado(banco)


def test_resto_do_app_funciona_sem_ia(cliente):
    cliente.app.dependency_overrides.pop(obter_cliente_ia)
    rodar(cliente, 503, "ia_nao_configurada")
    assert cliente.get("/api/compras-sugeridas").status_code == 200


# ------------------------------------------------------------------ liberação e confirmação

@pytest.mark.parametrize("liberado,corpo,codigo", [
    (False, None, "dados_proprios_bloqueados"),
    (False, CONFIRMA, "dados_proprios_bloqueados"),  # confirmar não libera
    (True, None, "confirmacao_necessaria"),
    (True, {}, "confirmacao_necessaria"),
    (True, {"confirmo_envio_ia": False}, "confirmacao_necessaria"),
    (True, CONFIRMA, None),
])
def test_agente_so_roda_liberado_e_com_confirmacao(cliente, banco, liberado, corpo, codigo):
    configurar(cliente, ia_permitir_dados_proprios=liberado)
    falso = modelo(cliente)
    r = cliente.post("/api/agente/rodadas", **({} if corpo is None else {"json": corpo}))
    if codigo is None:
        assert r.status_code == 200 and falso.enviados and contar(banco) == 1
        return
    assert r.status_code == 409 and r.json()["codigo"] == codigo, r.text
    assert falso.enviados == [] and contar(banco, UsoAgenteModelo) == 0
    nada_gravado(banco)


@pytest.mark.parametrize("valor", ["true", "sim", 1, None])
def test_confirmacao_so_aceita_verdadeiro_ou_falso(cliente, banco, valor):
    falso = modelo(cliente)
    r = cliente.post("/api/agente/rodadas", json={"confirmo_envio_ia": valor})
    assert r.status_code == 422 and falso.enviados == []


@pytest.mark.parametrize("liberado", [False, True])
@pytest.mark.parametrize("chave", [None, "chave-falsa"])
def test_situacao_diz_se_o_agente_esta_configurado_e_liberado(cliente, liberado, chave):
    configurar(cliente, ia_permitir_dados_proprios=liberado)
    modelo(cliente, chave=chave)
    assert cliente.get("/api/situacao").json()["agente"] == {"configurado": chave is not None, "liberado": liberado}


# ------------------------------------------------------------------ uma por vez

def test_rodada_simultanea_recebe_409(cliente, motor_teste):
    chamou, liberar, saida = threading.Event(), threading.Event(), {}

    def demorado(corpo):
        chamou.set()
        assert liberar.wait(30)
        return agora_e_concluir(corpo)

    modelo(cliente, demorado)
    primeira = threading.Thread(target=lambda: saida.update(r=cliente.post("/api/agente/rodadas", json=CONFIRMA)))
    primeira.start()
    try:
        assert chamou.wait(30)
        segunda = modelo(cliente)
        rodar(cliente, 409, "rodada_em_andamento")
        decidir(cliente, 1, "aprovado", 409, "rodada_em_andamento")
        assert segunda.enviados == []
        r = cliente.delete("/api/espaco")  # nem dá para apagar o espaço no meio
        assert r.status_code == 409 and r.json()["codigo"] == "rodada_em_andamento"
    finally:
        liberar.set()
        primeira.join(30)
    assert saida["r"].status_code == 200, saida["r"].text
    rodar(cliente)  # a marca foi solta


@pytest.mark.parametrize("minutos,http", [(-1, 200), (4, 409)])
def test_marca_vencida_nao_trava_o_agente(cliente, banco, minutos, http):
    espaco = espaco_do(cliente, banco)
    with banco() as s:
        s.add(TravaModelo(espaco_id=espaco, tipo="agente", dono="processo-que-caiu",
                                vence_em=datetime.now(timezone.utc) + timedelta(minutes=minutos)))
        s.commit()
    rodar(cliente, http)


def test_so_uma_conexao_consegue_a_marca(cliente, banco):
    espaco = espaco_do(cliente, banco)
    with banco() as a, banco() as b:
        assert espaco_repo.tomar_trava(a, espaco, "agente", "a", timedelta(minutes=1))
        a.commit()
        assert not espaco_repo.tomar_trava(b, espaco, "agente", "b", timedelta(minutes=1))


def test_rodada_que_perdeu_a_marca_nao_grava(cliente, banco):
    espaco = espaco_do(cliente, banco)

    def outra_toma(corpo):
        with banco() as s:
            s.get(TravaModelo, (espaco, "agente")).dono = "outra"
            s.commit()
        return agora_e_concluir(corpo)

    modelo(cliente, outra_toma)
    rodar(cliente, 409, "rodada_em_andamento")
    assert contar(banco) == 0 and contar(banco, TravaModelo) == 1  # a marca da outra fica


# ------------------------------------------------------------------ banco durante a rodada

def test_sem_transacao_aberta_enquanto_espera_o_modelo(cliente, motor_teste):
    abertas = []

    def olhar(corpo):
        abertas.append(motor_teste.pool.checkedout())
        return [comparar(), rascunho("F01", [AGORA])] if len(abertas) == 1 else [posicao(), concluir()]

    modelo(cliente, olhar)
    rodar(cliente)
    assert abertas == [0, 0]


def test_dados_que_mudam_no_meio_nao_geram_rascunho(cliente, banco):
    def mudar(corpo):
        assert cliente.put("/api/parametros", json=parametros(orcamento_90_dias=60000)).status_code == 200
        return agora_e_concluir(corpo)

    modelo(cliente, mudar)
    rodar(cliente, 409, "dados_mudaram_durante_rodada")
    nada_gravado(banco)


def test_parametros_esperam_a_rodada_terminar_de_gravar(cliente, monkeypatch):
    """Um PUT que chega depois da conferência da assinatura só grava depois do commit da rodada."""
    status = []
    put = threading.Thread(target=lambda: status.append(
        cliente.put("/api/parametros", json=parametros(orcamento_90_dias=60000)).status_code))
    original = servico.RodadaAgenteModelo

    def no_meio(**campos):  # chamado entre a conferência e o commit
        put.start()
        put.join(1)
        assert put.is_alive(), "o PUT gravou no meio da gravação da rodada"
        return original(**campos)

    monkeypatch.setattr(servico, "RodadaAgenteModelo", no_meio)
    rodar(cliente)
    put.join(10)
    assert status == [200]


def test_post_devolve_a_rodada_que_ele_gerou(cliente, monkeypatch):
    """Um segundo POST que chega antes da leitura da resposta não entra na frente."""
    original = servico.ultima
    segundo = []

    def antes_de_ler(sessao, espaco_id):
        monkeypatch.setattr(servico, "ultima", original)
        segundo.append(cliente.post("/api/agente/rodadas", json=CONFIRMA))
        return original(sessao, espaco_id)

    monkeypatch.setattr(servico, "ultima", antes_de_ler)
    rodar(cliente)
    assert segundo[0].status_code == 409 and segundo[0].json()["codigo"] == "rodada_em_andamento"


def test_rascunho_desatualizado(cliente):
    d = rodar(cliente)["rascunhos"][0]["id"]
    cliente.put("/api/parametros", json=parametros(orcamento_90_dias=260000))
    decidir(cliente, d, "aprovado", 409, "rascunho_desatualizado")
    decidir(cliente, d, "descartado", 409, "rascunho_desatualizado")
    r = cliente.get(f"/api/agente/rascunhos/{d}/mensagem")
    assert r.status_code == 409 and r.json()["codigo"] == "rascunho_desatualizado"


def test_rotas_de_rascunho_com_entrada_ruim(cliente):
    decidir(cliente, 999, "aprovado", 404, "rascunho_nao_encontrado")
    decidir(cliente, 999, "pendente", 422, "entrada_invalida")
    assert cliente.get("/api/agente/rascunhos/999/mensagem").status_code == 404


def test_segunda_compra_so_e_aprovada_depois_da_primeira(cliente, banco):
    """Nos dados de exemplo nenhuma segunda compra cabe no período: o segundo rascunho é criado
    direto no banco de testes, como cópia do primeiro."""
    primeiro = rodar(cliente)["rascunhos"][0]["id"]
    with banco() as s:
        a = s.get(RascunhoPedidoModelo, primeiro)
        campos = {c.name: getattr(a, c.name) for c in RascunhoPedidoModelo.__table__.columns if c.name != "id"}
        b = RascunhoPedidoModelo(**campos)
        s.add(b)
        s.flush()
        dados = s.get(ItemRascunhoModelo, (primeiro, AGORA)).dados | {"id": AGORA_2, "ordem": 2}
        s.add(ItemRascunhoModelo(espaco_id=b.espaco_id, rascunho_id=b.id, sugestao_id=AGORA_2, dados=dados))
        s.commit()
        segundo = b.id
    decidir(cliente, segundo, "aprovado", 409, "compra_anterior_pendente")
    decidir(cliente, primeiro, "aprovado")
    decidir(cliente, segundo, "aprovado")
    decidir(cliente, primeiro, "descartado", 409, "compra_posterior_aprovada")
    decidir(cliente, segundo, "descartado")
    decidir(cliente, primeiro, "descartado")


# ------------------------------------------------------------------ aprovados de rodadas anteriores

def aprovados(cliente):
    return [d["id"] for d in cliente.get("/api/agente/rodadas/ultima").json()["aprovados_anteriores"]]


def test_aprovado_continua_visivel_depois_de_outra_rodada(cliente):
    primeiro = rodar(cliente)["rascunhos"][0]["id"]
    decidir(cliente, primeiro, "aprovado")
    assert aprovados(cliente) == []  # é da última rodada: já está em `rascunhos`

    nova = rodar(cliente)
    assert [d["id"] for d in nova["aprovados_anteriores"]] == [primeiro] == aprovados(cliente)
    assert nova["aprovados_anteriores"][0]["status"] == "aprovado"
    assert nova["rascunhos"] == [] and nova["pendentes_anteriores"] == []
    assert cliente.get(f"/api/agente/rascunhos/{primeiro}/mensagem").status_code == 200
    assert outro_visitante(cliente).get("/api/agente/rodadas/ultima").json() is None

    decidir(cliente, primeiro, "descartado")
    assert aprovados(cliente) == []


def test_outro_visitante_com_rodada_propria_nao_ve_o_aprovado_alheio(cliente, motor_teste):
    decidir(cliente, rodar(cliente)["rascunhos"][0]["id"], "aprovado")
    rodar(cliente)
    outro = outro_visitante(cliente)
    enviar_exemplo(outro)
    assert rodar(outro)["aprovados_anteriores"] == []


def test_aprovados_do_mais_recente_para_o_mais_antigo_e_desatualizado(cliente, banco):
    antigo = rodar(cliente)["rascunhos"][0]["id"]
    decidir(cliente, antigo, "aprovado")
    assert cliente.put("/api/parametros", json=parametros(orcamento_90_dias=60000)).status_code == 200
    recente = rodar(cliente)["rascunhos"][0]["id"]  # dados novos: a compra entra de novo
    decidir(cliente, recente, "aprovado")
    rodar(cliente)
    assert aprovados(cliente) == [recente, antigo]

    with banco() as s:  # vale a hora da decisão, não a ordem de criação
        s.get(RascunhoPedidoModelo, antigo).decidido_em = datetime.now() + timedelta(hours=1)
        s.commit()
    assert aprovados(cliente) == [antigo, recente]

    decidir(cliente, antigo, "descartado", 409, "rascunho_desatualizado")
    assert aprovados(cliente) == [antigo, recente]


# ------------------------------------------------------------------ datas com hora

def test_datas_com_hora_saem_com_fuso(cliente):
    rodada = rodar(cliente)
    decidido = decidir(cliente, rodada["rascunhos"][0]["id"], "aprovado")
    situacao = cliente.get("/api/situacao").json()
    for texto in (rodada["iniciada_em"], decidido["decidido_em"], situacao["ultima_carga"]["carregada_em"],
                  situacao["espaco"]["expira_em"]):
        lida = datetime.fromisoformat(texto)
        assert lida.tzinfo is not None, texto
    # o mesmo instante do relógio que gravou
    assert abs(datetime.fromisoformat(rodada["iniciada_em"]) - datetime.now(timezone.utc)) < timedelta(minutes=2)


# ------------------------------------------------------------------ compras já aprovadas nas telas

def telas(cliente):
    """(sugestões marcadas em Compras, na ficha e na Visão geral)."""
    compras = cliente.get("/api/compras-sugeridas").json()
    marcadas = {f"{s['sku']}" for s in compras["sugestoes"] if s["ja_aprovada"]}
    return compras, marcadas, cliente.get("/api/visao-geral").json()["compras"]["agora"]


def rascunho_aprovado(cliente):
    return decidir(cliente, rodar(cliente)["rascunhos"][0]["id"], "aprovado")


def test_aprovar_e_descartar_marcam_e_desmarcam(cliente):
    antes_compras, marcadas, antes = telas(cliente)
    assert marcadas == set() and antes["ja_aprovadas"] == 0

    pedido = rascunho_aprovado(cliente)
    compras, marcadas, agora = telas(cliente)
    ids = {i["id"] for i in pedido["itens"]}
    assert marcadas == {i.split("#")[0] for i in ids}
    assert sum(s["ja_aprovada"] for s in compras["sugestoes"]) == len(ids)
    no_primeiro_dia = [s for s in compras["sugestoes"] if s["ja_aprovada"] and s["grupo"] == "agora"]
    assert agora["ja_aprovadas"] == len(no_primeiro_dia) >= 1
    assert agora["sugestoes"] == antes["sugestoes"] - len(no_primeiro_dia)
    assert agora["valor"] == pytest.approx(antes["valor"] - sum(s["valor"] for s in no_primeiro_dia))
    # o orçamento e a conta não mudam
    assert compras["totais"] == antes_compras["totais"]
    assert compras["pedidos_aprovados_antes_da_mudanca"] == 0
    sku = AGORA.split("#")[0]
    ficha = cliente.get(f"/api/skus/{sku}").json()["sugestoes_compra"]
    assert [s["ja_aprovada"] for s in ficha][0] is True

    decidir(cliente, pedido["id"], "descartado")
    assert telas(cliente)[1:] == (set(), antes)


def test_compra_antecipada_fica_marcada_sem_mexer_no_que_falta_agora(cliente):
    _, _, antes = telas(cliente)
    modelo(cliente, [comparar(), rascunho("F01", [AGORA, "SKU-017#1"])], [posicao(), concluir()])
    pedido = rascunho_aprovado(cliente)
    assert [i["sku"] for i in pedido["itens"] if i["dias_antecipados"]] == ["SKU-017"]
    compras, marcadas, agora = telas(cliente)
    assert marcadas == {"SKU-015", "SKU-017"}
    antecipada = [s for s in compras["sugestoes"] if s["ja_aprovada"] and s["sku"] == "SKU-017"]
    assert [s["grupo"] for s in antecipada] == ["proximas"]  # continua onde a conta a pôs
    # só a compra que era de agora sai do que falta fazer
    assert agora["ja_aprovadas"] == 1 and agora["sugestoes"] == antes["sugestoes"] - 1


def test_parametro_mudado_depois_de_aprovar(cliente):
    rascunho_aprovado(cliente)
    assert cliente.put("/api/parametros", json=parametros(orcamento_90_dias=60000)).status_code == 200
    compras, marcadas, agora = telas(cliente)
    assert marcadas == set() and agora["ja_aprovadas"] == 0
    assert compras["pedidos_aprovados_antes_da_mudanca"] == 1


def test_outro_visitante_nao_ve_a_marca(cliente):
    rascunho_aprovado(cliente)
    outro = outro_visitante(cliente)
    enviar_exemplo(outro)
    assert outro.put("/api/parametros", json=parametros()).status_code == 200
    compras, marcadas, agora = telas(outro)
    assert marcadas == set() and agora["ja_aprovadas"] == 0
    assert compras["pedidos_aprovados_antes_da_mudanca"] == 0


def test_planilha_diz_o_que_ja_foi_aprovado(cliente):
    pedido = rascunho_aprovado(cliente)
    livro, _, _ = conferir_totais(cliente)  # o aprovado não soma em "pedir agora" nem em "programar"
    detalhes, _ = tabela(livro["Detalhes"])
    assert sum(l["Já aprovada"] == "sim" for l in detalhes) == len(pedido["itens"])
    compras, _ = tabela(livro["O que comprar"], 2)
    assert sum(l["Situação"] == "Já aprovada" for l in compras) == len(pedido["itens"])
    assert "em compras aprovadas" in livro["Resumo"]["A3"].value


def test_resumo_dos_passos_no_singular_e_no_plural(cliente):
    modelo(cliente, [chamada("detalhar_skus", skus=["SKU-015"]), rascunho("F01", [AGORA]), comparar()],
           [posicao(), concluir()])
    resumos = [p["resumo"] for p in rodar(cliente)["passos"]]
    assert resumos[:2] == ["1 produto detalhado.", "Rascunho para o Fornecedor F01 com 1 compra."]


def test_rodada_gravada_leva_o_que_o_simulador_indica(cliente):
    rodada = rodar(cliente)  # o roteiro padrão mantém o atual, que não é o do Simulador
    assert rodada["recomendacao"]["niveis_do_simulador"] == {"A": 0.99, "B": 0.99, "C": 0.99}
    modelo(cliente, [comparar()], [rascunho("F01", [AGORA]), posicao("uniforme_0.99"), concluir()])
    assert rodar(cliente)["recomendacao"]["niveis_do_simulador"] is None


def test_riscos_e_frases_do_app_sao_gravados_e_rodada_antiga_abre(cliente, banco):
    usar = {"id": AGORA, "codigo": "prazo_varia_muito"}
    modelo(cliente, [comparar()], [rascunho("F01", [AGORA], riscos=[usar]), posicao(),
                                   chamada("concluir", resumo="Feito.", principal_risco=usar)])
    rodada = rodar(cliente)
    assert rodada["rascunhos"][0]["riscos"][0]["texto"].startswith("O prazo de entrega varia muito")
    assert rodada["resumo_do_app"][0].startswith("Principal risco") and len(rodada["resumo_do_app"]) == 2
    assert rodada["recomendacao"]["comparacao_com_o_simulador"]

    # como as rodadas gravadas antes: riscos em texto, sem frases nem comparação
    with banco() as s:
        gravada = s.query(RodadaAgenteModelo).one()
        gravada.passos = [{k: v for k, v in p.items() if k != "frases_do_app"} for p in gravada.passos]
        gravada.recomendacao = {k: v for k, v in gravada.recomendacao.items()
                                if k not in ("comparacao_com_o_simulador", "niveis_do_simulador")}
        s.query(RascunhoPedidoModelo).one().riscos = ["O fornecedor pode atrasar."]
        s.commit()
    antiga = cliente.get("/api/agente/rodadas/ultima").json()
    assert antiga["rascunhos"][0]["riscos"] == ["O fornecedor pode atrasar."]
    assert antiga["resumo_do_app"] == [] and antiga["recomendacao"]["comparacao_com_o_simulador"] == []
