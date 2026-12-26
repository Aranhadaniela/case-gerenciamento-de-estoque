"""Um espaço por visitante. Só o estoque_teste, dados fictícios e modelo falso."""
import io
import logging
import threading
from datetime import timedelta

import pytest
from openpyxl import load_workbook
from sqlalchemy import func, select, text, update

from app.banco import Base, criar_fabrica_sessoes, criar_tabelas
from app.modelos import (ConjuntoDadosModelo, EspacoModelo, SkuModelo,
                         TravaModelo, UsoAgenteModelo)
from app.repositorios import espaco_repo
from app.rotas.agente import obter_cliente_ia
from app.servicos import carga_dados, espacos, parametros_servico
from app.servicos import situacao as servico_situacao
from scripts import recriar_banco
from tests.auxiliares_api import (CONFIRMA, arquivos_de_exemplo, arquivos_recortados, configurar, criar_cliente,
                                  enviar_exemplo, outro_visitante, parametros_de_exemplo)
from tests.banco_de_teste import apagar_foto, guardar, limpar_banco, restaurar
from tests.modelo_falso import ModeloFalso

MARCA, ORCAMENTO_MARCADO = "SEGREDO", 123457


@pytest.fixture
def cliente(motor_teste):
    return criar_cliente(motor_teste)


@pytest.fixture
def banco(motor_teste):
    return criar_fabrica_sessoes(motor_teste)


def arquivos_marcados(arquivos=arquivos_de_exemplo) -> dict:
    """Os dados de exemplo com códigos e nomes que só o dono pode ver."""
    return {nome: (arq, dado.replace(b"SKU-", b"SEGREDO-").replace(b"Fornecedor ", b"SEGREDO ")
                   .replace("Produto fictício".encode(), b"SEGREDO produto"), tipo)
            for nome, (arq, dado, tipo) in arquivos().items()}


def modelo(cliente, *respostas, **opcoes) -> ModeloFalso:
    falso = ModeloFalso(*respostas, **opcoes)
    cliente.app.dependency_overrides[obter_cliente_ia] = lambda: falso.cliente
    return falso


def ok(r, status=200):
    assert r.status_code == status, r.text
    return r


def contar(banco, modelo_da_tabela):
    with banco() as s:
        return s.scalar(select(func.count()).select_from(modelo_da_tabela))


def espacos_de_visitantes(banco) -> int:
    return contar(banco, EspacoModelo)


def envelhecer(banco, cliente, **quanto):
    with banco() as s:
        s.execute(update(EspacoModelo)
                  .where(EspacoModelo.codigo_hash == espacos.assinar_codigo(cliente.cookies["espaco"]))
                  .values(ultimo_uso=espacos.agora() - timedelta(**quanto)))
        s.commit()


def situacao(cliente) -> dict:
    return ok(cliente.get("/api/situacao")).json()


# ------------------------------------------------------------------ dois visitantes, todas as rotas

GETS = ["/api/situacao", "/api/parametros", "/api/visao-geral", "/api/compras-sugeridas",
        "/api/compras-sugeridas/planilha", "/api/rupturas", "/api/estoque-parado", "/api/skus", "/api/skus/{sku}",
        "/api/simulador", "/api/agente/rodadas/ultima", "/api/agente/rascunhos/{rascunho_id}/mensagem", "/api/saude"]


def _corpo_de_parametros(_):
    return {"json": parametros_de_exemplo(orcamento_90_dias=ORCAMENTO_MARCADO + 1)}


# Cada rota da API e o que mandar nela. Rota nova sem uma linha aqui faz o teste de cobertura falhar.
ROTAS = {("GET", caminho): lambda _: {} for caminho in GETS} | {
    ("PUT", "/api/parametros"): _corpo_de_parametros,
    ("PUT", "/api/estoque-parado/{sku}"): lambda _: {"json": {"status": "decidido", "observacao": "SEGREDO nova"}},
    ("POST", "/api/dados"): lambda _: {"files": arquivos_marcados(arquivos_recortados)},
    ("POST", "/api/agente/rodadas"): lambda _: {"json": CONFIRMA},
    ("PUT", "/api/agente/rascunhos/{rascunho_id}"): lambda _: {"json": {"status": "descartado"}},
    ("GET", "/api/dados/exemplo"): lambda _: {},
    ("POST", "/api/dados/exemplo"): lambda _: {},
    ("DELETE", "/api/espaco"): lambda _: {},
}


def test_toda_rota_da_api_esta_no_teste_de_isolamento(cliente):
    existentes = {(m.upper(), c) for c, ms in cliente.app.openapi()["paths"].items() for m in ms}
    assert existentes == set(ROTAS)


def pedir(cliente, metodo, caminho, ids):
    return cliente.request(metodo, caminho.format(**ids), **ROTAS[metodo, caminho](ids))


def retrato(cliente, ids) -> dict:
    """Tudo o que um visitante consegue ler."""
    saida = {}
    for caminho in GETS:
        r = cliente.get(caminho.format(**ids))
        if "planilha" in caminho and r.status_code == 200:  # o arquivo tem a hora: comparar as células
            livro = load_workbook(io.BytesIO(r.content))
            corpo = str([[c.value for c in linha] for aba in livro for linha in aba.iter_rows()])
        else:
            corpo = r.text
        saida[caminho] = (r.status_code, corpo)
    return saida


# Os códigos que o dono vai ter (banco zerado): os outros os pedem antes e depois.
IDS = {"sku": "SEGREDO-027", "rascunho_id": 1}


@pytest.fixture(scope="module")
def cenario(motor_teste):
    """Monta uma vez o que todos os casos usam e guarda cópias do banco, com e sem o rascunho aprovado.
    Três visitantes: o dono, outro com os próprios dados e um sem cookie."""
    dono = criar_cliente(motor_teste)
    configurar(dono, ia_permitir_dados_proprios=True)
    modelo(dono)
    com_dados, sem_cookie = outro_visitante(dono), outro_visitante(dono)
    enviar_exemplo(com_dados, arquivos_recortados())

    antes = retrato(com_dados, IDS), retrato(sem_cookie, IDS)
    for visto in antes:
        assert visto["/api/skus/{sku}"][0] in (404, 409)
        assert visto["/api/agente/rascunhos/{rascunho_id}/mensagem"][0] == 404
    assert antes[0]["/api/visao-geral"][0] == 200 and antes[1]["/api/visao-geral"][0] == 409

    # o dono grava de tudo: dados, parâmetros, decisão, rodada e aprovação
    ok(dono.post("/api/dados", files=arquivos_marcados(arquivos_recortados)))
    ok(dono.put("/api/parametros", json=parametros_de_exemplo(orcamento_90_dias=ORCAMENTO_MARCADO)))
    ok(dono.put(f"/api/estoque-parado/{IDS['sku']}", json={"status": "em_analise", "observacao": "SEGREDO obs"}))
    assert ok(dono.post("/api/agente/rodadas", json=CONFIRMA)).json()["rascunhos"][0]["id"] == IDS["rascunho_id"]
    guardar(motor_teste, "foto_pendente")
    ok(dono.put("/api/agente/rascunhos/1", json={"status": "aprovado"}))
    guardar(motor_teste, "foto_aprovado")
    assert (retrato(com_dados, IDS), retrato(sem_cookie, IDS)) == antes  # nada do dono apareceu

    yield dono, {"dono": dono.cookies["espaco"], "com_dados": com_dados.cookies["espaco"]}, antes
    for foto in ("foto_pendente", "foto_aprovado"):
        apagar_foto(motor_teste, foto)


@pytest.mark.parametrize("metodo,caminho", list(ROTAS))
def test_um_visitante_nao_ve_nem_muda_o_do_outro(cenario, motor_teste, metodo, caminho):
    app_do_cenario, codigos, antes = cenario
    restaurar(motor_teste, "foto_aprovado" if "{rascunho_id}" in caminho else "foto_pendente")
    dono, com_dados, sem_cookie = (outro_visitante(app_do_cenario) for _ in range(3))
    dono.cookies.set("espaco", codigos["dono"])
    com_dados.cookies.set("espaco", codigos["com_dados"])

    # 1) o que o dono faz pela rota testada não aparece para ninguém
    # a demonstração é recusada para quem já tem dados
    esperado = 409 if (metodo, caminho) == ("POST", "/api/dados/exemplo") else 204 if metodo == "DELETE" else 200
    ok(pedir(dono, metodo, caminho, IDS), esperado)
    assert (retrato(com_dados, IDS), retrato(sem_cookie, IDS)) == antes

    # 2) e o que os outros fazem nessa rota não muda nada do dono
    do_dono = retrato(dono, IDS)
    if metodo != "DELETE":  # essa rota apagou o que era dele
        assert any(MARCA in corpo for _, corpo in do_dono.values())
    for alheio in (com_dados, outro_visitante(app_do_cenario)):
        r = pedir(alheio, metodo, caminho, IDS)
        if "{rascunho_id}" in caminho:
            assert r.status_code == 404 and r.json()["codigo"] == "rascunho_nao_encontrado"
        elif metodo == "GET" and "planilha" not in caminho:
            assert MARCA not in r.text.replace(IDS["sku"], "") and str(ORCAMENTO_MARCADO) not in r.text
    assert retrato(dono, IDS) == do_dono


# ------------------------------------------------------------------ abrir vazio, parâmetros, envio e apagar

def test_abrir_o_app_nao_cria_nada(cliente, banco):
    for caminho in GETS:
        r = cliente.get(caminho.format(sku="SKU-001", rascunho_id=1))
        assert "set-cookie" not in r.headers
    assert situacao(cliente)["agente"] == {"configurado": True, "liberado": False}
    assert espacos_de_visitantes(banco) == 0 and contar(banco, ConjuntoDadosModelo) == 0


def test_parametros_antes_dos_dados(cliente, banco):
    r = ok(cliente.put("/api/parametros", json=parametros_de_exemplo(orcamento_90_dias=1234)))
    assert "espaco=" in r.headers["set-cookie"]
    s = situacao(cliente)
    assert s["tem_parametros"] and not s["tem_dados"] and s["espaco"]["expira_em"]
    assert ok(cliente.get("/api/visao-geral"), 409).json()["codigo"] == "dados_nao_carregados"
    assert espacos_de_visitantes(banco) == 1 and contar(banco, ConjuntoDadosModelo) == 0
    ok(cliente.post("/api/dados", files=arquivos_de_exemplo()))
    ok(cliente.get("/api/visao-geral"))
    assert ok(cliente.get("/api/parametros")).json()["orcamento_90_dias"] == 1234
    assert espacos_de_visitantes(banco) == 1


def test_reenvio_mantem_parametros_e_decisoes_e_desatualiza_rascunhos(cliente):
    configurar(cliente, ia_permitir_dados_proprios=True)
    ok(cliente.post("/api/dados", files=arquivos_de_exemplo()))
    ok(cliente.put("/api/parametros", json=parametros_de_exemplo(orcamento_90_dias=200000)))
    ok(cliente.put("/api/estoque-parado/SKU-027", json={"status": "decidido", "observacao": "fica"}))
    rascunho = rodar(cliente).json()["rascunhos"][0]["id"]
    ok(cliente.post("/api/dados", files=arquivos_marcados()))
    assert ok(cliente.get("/api/parametros")).json()["orcamento_90_dias"] == 200000
    r = ok(cliente.put(f"/api/agente/rascunhos/{rascunho}", json={"status": "aprovado"}), 409)
    assert r.json()["codigo"] == "rascunho_desatualizado"
    ok(cliente.post("/api/dados", files=arquivos_de_exemplo()))
    assert "fica" in cliente.get("/api/estoque-parado").text


def test_totais_iguais_com_outros_conjuntos_no_banco(cliente):
    def totais():
        return [ok(cliente.get(c)).json()["totais"] for c in
                ("/api/compras-sugeridas", "/api/rupturas", "/api/estoque-parado")]

    enviar_exemplo(cliente)
    antes = totais()
    enviar_exemplo(outro_visitante(cliente))
    ok(outro_visitante(cliente).post("/api/dados", files=arquivos_marcados()))
    assert totais() == antes


def linhas_por_tabela(banco) -> dict:
    with banco() as s:
        return {t.name: s.scalar(select(func.count()).select_from(t)) for t in Base.metadata.sorted_tables}


def test_apagar_o_espaco(cliente, banco):
    configurar(cliente, ia_permitir_dados_proprios=True)
    outro = outro_visitante(cliente)
    enviar_exemplo(outro)
    so_o_outro = linhas_por_tabela(banco)

    enviar_exemplo(cliente)
    ok(cliente.put("/api/estoque-parado/SKU-027", json={"status": "decidido"}))
    rascunho = rodar(cliente).json()["rascunhos"][0]["id"]
    ok(cliente.put(f"/api/agente/rascunhos/{rascunho}", json={"status": "aprovado"}))

    r = ok(cliente.delete("/api/espaco"), 204)
    cabecalho = r.headers["set-cookie"].lower()
    assert "espaco=" in cabecalho and "max-age=0" in cabecalho and "path=/" in cabecalho
    assert "espaco" not in cliente.cookies and situacao(cliente)["skus"] == 0
    # só sobra o do outro visitante, mais a contagem de rodadas (número do espaço e hora)
    assert linhas_por_tabela(banco) == so_o_outro | {"uso_agente": 1}
    assert situacao(outro)["skus"] == 30
    ok(cliente.delete("/api/espaco"), 204)  # de novo, já sem espaço


@pytest.mark.parametrize("cookie", [None, "codigo-inventado"])
def test_apagar_sem_espaco_responde_com_sucesso(cliente, banco, cookie):
    if cookie:
        cliente.cookies.set("espaco", cookie)
    r = ok(cliente.delete("/api/espaco"), 204)
    assert "max-age=0" in r.headers["set-cookie"].lower() and espacos_de_visitantes(banco) == 0


def test_apagar_leva_tambem_um_espaco_vencido(cliente, banco):
    enviar_exemplo(cliente)
    envelhecer(banco, cliente, hours=25)
    ok(cliente.delete("/api/espaco"), 204)
    assert set(linhas_por_tabela(banco).values()) == {0}


# ------------------------------------------------------------------ cookie

def test_mudanca_recusada_nao_cria_espaco(cliente, banco):
    ruim = arquivos_de_exemplo() | {"skus": ("skus.csv", b"sku\nA\n", "text/csv")}
    respostas = [ok(cliente.put("/api/parametros", json={}), 422), ok(cliente.post("/api/dados", files=ruim), 422),
                 ok(cliente.put("/api/estoque-parado/NAO", json={"status": "pendente"}), 409),
                 ok(cliente.put("/api/agente/rascunhos/1", json={"status": "aprovado"}), 404)]
    configurar(cliente, ia_permitir_dados_proprios=True)
    respostas.append(ok(cliente.post("/api/agente/rodadas", json=CONFIRMA), 409))
    assert not any("set-cookie" in r.headers for r in respostas)
    assert espacos_de_visitantes(banco) == 0


@pytest.mark.parametrize("horas,dias", [(24, 30), (24 * 40, 47)])
def test_atributos_do_cookie(cliente, horas, dias):
    configurar(cliente, espaco_horas=horas, cookie_secure=True)
    cabecalho = ok(cliente.put("/api/parametros", json=parametros_de_exemplo())).headers["set-cookie"].lower()
    for trecho in ("espaco=", "httponly", "samesite=lax", "path=/", "secure", f"max-age={dias * 86400}"):
        assert trecho in cabecalho
    assert "domain" not in cabecalho


def test_cookie_sem_secure_quando_configurado(cliente):
    cabecalho = ok(cliente.put("/api/parametros", json=parametros_de_exemplo())).headers["set-cookie"].lower()
    assert "secure" not in cabecalho


def test_codigo_nao_vai_para_o_log_nem_para_o_banco(cliente, motor_teste, caplog, monkeypatch):
    with caplog.at_level(logging.DEBUG):
        ok(cliente.put("/api/parametros", json=parametros_de_exemplo()))
        codigo = cliente.cookies["espaco"]
        ok(cliente.get("/api/situacao"))
        monkeypatch.setattr(servico_situacao, "obter", lambda *_: 1 / 0)
        ok(cliente.get("/api/situacao"), 500)
    registros = [r for r in caplog.records if r.name.startswith(("estoque", "sqlalchemy", "app"))]
    assert registros and all(codigo not in r.getMessage() for r in registros)
    assert codigo not in caplog.text.replace(f"espaco={codigo}", "")  # o cliente de teste não loga o cookie
    assert f"espaco={codigo}" not in caplog.text
    assert len(codigo) >= 43
    with motor_teste.connect() as c:
        tudo = "".join(str(c.execute(select(t)).all()) for t in Base.metadata.sorted_tables)
    assert codigo not in tudo and espacos.assinar_codigo(codigo) in tudo


def test_no_store_em_toda_resposta_da_api(cliente, monkeypatch):
    respostas = [cliente.get(c.format(sku="SKU-001", rascunho_id=1)) for c in GETS]
    respostas += [cliente.get("/api/nao-existe"),
                  cliente.put("/api/parametros", json={}, headers={"Origin": "http://evil.exemplo"}),
                  cliente.put("/api/parametros", json={})]
    monkeypatch.setattr(servico_situacao, "obter", lambda *_: 1 / 0)
    respostas.append(ok(cliente.get("/api/situacao"), 500))
    assert all(r.headers["cache-control"] == "no-store" for r in respostas)


@pytest.mark.parametrize("cookie", ["codigo-inventado", "'; drop table espacos;--", "x" * 4000])
def test_cookie_falso_abre_vazio_sem_erro(cliente, banco, cookie):
    cliente.cookies.set("espaco", cookie)
    s = situacao(cliente)
    assert s["espaco"] == {"expira_em": None, "expirado": True} and not s["tem_dados"] and not s["tem_parametros"]
    assert "set-cookie" not in cliente.get("/api/visao-geral").headers and espacos_de_visitantes(banco) == 0


def test_cookie_vencido_abre_vazio_e_a_mudanca_cria_outro_espaco(cliente, banco):
    ok(cliente.post("/api/dados", files=arquivos_marcados()))
    velho = cliente.cookies["espaco"]
    envelhecer(banco, cliente, hours=25)
    s = situacao(cliente)
    assert s["espaco"] == {"expira_em": None, "expirado": True} and not s["tem_dados"] and not s["tem_parametros"]
    assert ok(cliente.get("/api/skus"), 409).json()["codigo"] == "dados_nao_carregados"
    ok(cliente.put("/api/parametros", json=parametros_de_exemplo()))
    assert cliente.cookies["espaco"] != velho and situacao(cliente)["espaco"]["expirado"] is False


def test_ultimo_uso_e_gravado_de_tempos_em_tempos_e_renova_o_cookie(cliente, banco, monkeypatch):
    ok(cliente.put("/api/parametros", json=parametros_de_exemplo()))
    expira = situacao(cliente)["espaco"]["expira_em"]
    r = cliente.get("/api/situacao")
    assert "set-cookie" not in r.headers and r.json()["espaco"]["expira_em"] == expira  # não grava a cada leitura
    envelhecer(banco, cliente, minutes=6)
    r = cliente.get("/api/situacao")
    assert "max-age=" in r.headers["set-cookie"].lower() and r.json()["espaco"]["expira_em"] > expira

    envelhecer(banco, cliente, minutes=6)
    monkeypatch.setattr(espaco_repo, "marcar_uso", lambda *_: 1 / 0)
    r = cliente.get("/api/parametros")  # a falha na gravação não derruba a consulta
    assert r.status_code == 200 and "set-cookie" not in r.headers


def test_get_le_uma_foto_unica_do_banco(cliente, monkeypatch):
    original, vistos = servico_situacao.obter, []

    def olhar(sessao, *resto):
        vistos.append(sessao.scalar(text("show transaction_isolation")))
        return original(sessao, *resto)

    monkeypatch.setattr(servico_situacao, "obter", olhar)
    situacao(cliente)
    assert vistos == ["repeatable read"]


# ------------------------------------------------------------------ limpeza e limites

def test_limpeza_apaga_so_os_vencidos(cliente, banco):
    vencido, ativo, ocupado = cliente, outro_visitante(cliente), outro_visitante(cliente)
    for v in (vencido, ativo, ocupado):
        ok(v.post("/api/dados", files=arquivos_de_exemplo()))
    ok(vencido.put("/api/parametros", json=parametros_de_exemplo()))
    envelhecer(banco, vencido, hours=25)
    envelhecer(banco, ocupado, hours=25)
    with banco() as s:
        quem = s.scalar(select(EspacoModelo.id).where(
            EspacoModelo.codigo_hash == espacos.assinar_codigo(ocupado.cookies["espaco"])))
        assert espaco_repo.tomar_trava(s, quem, "agente", "rodando", timedelta(minutes=5))
        s.commit()
    assert contar(banco, ConjuntoDadosModelo) == 3
    ok(outro_visitante(cliente).put("/api/parametros", json=parametros_de_exemplo()))
    assert contar(banco, ConjuntoDadosModelo) == 2 and contar(banco, SkuModelo) == 60  # ativo e ocupado
    assert espacos_de_visitantes(banco) == 3  # ativo, ocupado e o novo
    assert situacao(ativo)["skus"] == 30


def test_limite_de_espacos_com_dados(cliente, banco):
    configurar(cliente, limite_espacos_com_dados=1)
    primeiro, segundo = cliente, outro_visitante(cliente)
    ok(primeiro.post("/api/dados", files=arquivos_de_exemplo()))
    r = ok(segundo.post("/api/dados", files=arquivos_de_exemplo()), 503)
    assert r.json()["codigo"] == "limite_de_espacos"
    assert "set-cookie" not in r.headers and espacos_de_visitantes(banco) == 1
    ok(segundo.put("/api/parametros", json=parametros_de_exemplo()))  # sem CSVs não ocupa vaga
    ok(segundo.post("/api/dados", files=arquivos_de_exemplo()), 503)
    assert situacao(segundo)["tem_dados"] is False
    ok(primeiro.post("/api/dados", files=arquivos_marcados()))  # quem já tem só troca
    envelhecer(banco, primeiro, hours=25)
    ok(segundo.post("/api/dados", files=arquivos_de_exemplo()))  # a limpeza abriu a vaga


def rodar(cliente, status=200, codigo=None):
    r = ok(cliente.post("/api/agente/rodadas", json=CONFIRMA), status)
    if codigo:
        assert r.json()["codigo"] == codigo
    return r


def test_limite_do_agente_por_espaco_e_total(cliente, banco):
    configurar(cliente, ia_permitir_dados_proprios=True, ia_rodadas_por_espaco_dia=2, ia_rodadas_por_dia=3)
    a, b, c = cliente, outro_visitante(cliente), outro_visitante(cliente)
    for v in (a, b, c):
        enviar_exemplo(v)
    rodar(a)
    ok(a.post("/api/dados", files=arquivos_de_exemplo()))  # reenviar não zera a contagem
    rodar(a)
    falso = modelo(cliente)
    rodar(a, 429, "limite_rodadas_espaco")
    assert falso.enviados == []
    rodar(b)
    rodar(b, 429, "limite_rodadas_total")
    rodar(c, 429, "limite_rodadas_total")
    with banco() as s:  # passadas 24 horas, volta a valer
        s.execute(update(UsoAgenteModelo).values(quando=espacos.agora() - timedelta(hours=25)))
        s.commit()
    rodar(a)


def test_so_conta_rodada_que_chamou_o_modelo(cliente, banco):
    enviar_exemplo(cliente)
    rodar(cliente, 409, "dados_proprios_bloqueados")
    configurar(cliente, ia_permitir_dados_proprios=True)
    modelo(cliente, chave=None)
    rodar(cliente, 503)
    assert contar(banco, UsoAgenteModelo) == 0


@pytest.mark.parametrize("resposta,status", [(429, 429), (503, 502)])
def test_rodada_que_falha_depois_de_chamar_conta(cliente, banco, resposta, status):
    configurar(cliente, ia_permitir_dados_proprios=True)
    enviar_exemplo(cliente)
    modelo(cliente, resposta)
    rodar(cliente, status)
    assert contar(banco, UsoAgenteModelo) == 1 and contar(banco, TravaModelo) == 0  # uma, mesmo com nova tentativa


def test_erro_500_depois_de_criar_o_espaco_ainda_manda_o_cookie(cliente, monkeypatch):
    monkeypatch.setattr(parametros_servico, "obter", lambda *_: 1 / 0)
    r = ok(cliente.put("/api/parametros", json=parametros_de_exemplo()), 500)
    assert "espaco=" in r.headers["set-cookie"]


# ------------------------------------------------------------------ envio com falha e simultâneo

@pytest.mark.parametrize("ja_tem_espaco", [False, True])
def test_envio_com_falha_na_gravacao_nao_muda_nada(cliente, banco, monkeypatch, ja_tem_espaco):
    if ja_tem_espaco:
        ok(cliente.put("/api/parametros", json=parametros_de_exemplo(orcamento_90_dias=1234)))
    antes = situacao(cliente), ok(cliente.get("/api/parametros")).json()
    original = carga_dados.gravar

    def gravar_e_quebrar(*args):
        original(*args)
        raise RuntimeError("falha no meio")

    monkeypatch.setattr(carga_dados, "gravar", gravar_e_quebrar)
    r = ok(cliente.post("/api/dados", files=arquivos_marcados()), 500)
    assert "set-cookie" not in r.headers
    assert (situacao(cliente), ok(cliente.get("/api/parametros")).json()) == antes
    assert contar(banco, ConjuntoDadosModelo) == 0 and contar(banco, SkuModelo) == 0
    assert espacos_de_visitantes(banco) == int(ja_tem_espaco) and contar(banco, TravaModelo) == 0


def test_dois_envios_simultaneos_no_mesmo_espaco(cliente, banco, monkeypatch):
    ok(cliente.put("/api/parametros", json=parametros_de_exemplo()))
    original, chegou, liberar, saida = carga_dados.gravar, threading.Event(), threading.Event(), {}

    def demorado(*args):
        chegou.set()
        assert liberar.wait(30)
        return original(*args)

    monkeypatch.setattr(carga_dados, "gravar", demorado)
    primeiro = threading.Thread(target=lambda: saida.update(r=cliente.post("/api/dados", files=arquivos_de_exemplo())))
    primeiro.start()
    try:
        assert chegou.wait(30)
        for r in (cliente.post("/api/dados", files=arquivos_marcados()), cliente.delete("/api/espaco")):
            assert r.status_code == 409 and r.json()["codigo"] == "envio_em_andamento", r.text
    finally:
        liberar.set()
        primeiro.join(30)
    assert saida["r"].status_code == 200, saida["r"].text
    assert MARCA not in cliente.get("/api/skus").text and contar(banco, TravaModelo) == 0


# ------------------------------------------------------------------ recriar o banco

def test_banco_da_versao_com_exemplo_e_recusado(motor_teste):
    """Colunas a mais (ou que passaram a aceitar vazio) também são formato antigo."""
    limpar_banco(motor_teste)
    for mudanca in ("alter table conjuntos_dados add column exemplo boolean not null default false",
                    "alter table espacos alter column conjunto_id set not null"):
        Base.metadata.drop_all(motor_teste)
        Base.metadata.create_all(motor_teste)
        with motor_teste.begin() as c:
            c.execute(text(mudanca))
        with pytest.raises(RuntimeError, match="recriar_banco"):
            criar_tabelas(motor_teste)
    limpar_banco(motor_teste)
    criar_tabelas(motor_teste)


def test_formato_antigo_e_recusado_e_recriar_exige_o_nome(motor_teste, capsys):
    Base.metadata.drop_all(motor_teste)
    with motor_teste.begin() as c:
        c.execute(text("create table skus (sku text primary key)"))
        c.execute(text("drop table if exists trava_agente"))
        c.execute(text("create table trava_agente (id int)"))
    with pytest.raises(RuntimeError, match="recriar_banco"):
        criar_tabelas(motor_teste)
    assert not recriar_banco.executar(motor_teste, perguntar=lambda _: "outro_nome")
    with motor_teste.connect() as c:
        assert c.scalar(text("select to_regclass('trava_agente')"))  # nada foi apagado
    assert recriar_banco.executar(motor_teste, perguntar=lambda _: motor_teste.url.database)
    assert motor_teste.url.database in capsys.readouterr().out
    with motor_teste.connect() as c:
        assert c.scalar(text("select to_regclass('trava_agente')")) is None
    criar_tabelas(motor_teste)
