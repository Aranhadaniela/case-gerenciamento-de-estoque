"""O agente sem banco: ciclo, regras, cliente HTTP e dados enviados. Modelo falso e dados fictícios."""
import json
import logging

import httpx
import pandas as pd
import pytest

from app.agente.riscos import riscos_da_compra
from app.agente import erros
from app.agente.cliente import ClienteIA
from app.agente.contexto import Contexto
from app.agente.execucao import MAXIMO_CHAMADAS, executar
from app.agente.mensagem import montar_mensagem
from app.agente.regras import ErroDeRegra, conferir_rascunho, texto_sem_numeros
from app.calculo.antecipacao import antecipar_compra
from app.config import Configuracoes
from app.dados.leitor import ARQUIVOS
from app.modelos import AcaoEstoqueParadoModelo
from app.servicos import carga_dados, parametros_servico
from scripts.gerar_exemplo import PASTA_PADRAO
from tests.modelo_falso import (CHAVE, ModeloFalso, chamada, comparar, concluir, posicao,
                                 rascunho)

AGORA = "SKU-015#1"  # a única compra "agora" dos dados de exemplo (fornecedor F01)
DIA = pd.Timestamp


def entradas():
    conteudos = {arq: (PASTA_PADRAO / arq).read_bytes() for arq, _ in ARQUIVOS.values()}
    tabelas = carga_dados.processar(conteudos)[0]
    return tabelas, parametros_servico.parametros_de_json((PASTA_PADRAO / "parametros.json").read_bytes())


@pytest.fixture(scope="module")
def contexto():
    return Contexto(*entradas())


def rodar(contexto, *respostas):
    falso = ModeloFalso(*respostas)
    return executar(contexto, falso.cliente), falso


def erros_de(falso, chamada_n=-1) -> str:
    """Os erros devolvidos ao modelo no último pedido enviado."""
    return " ".join(json.loads(m["content"]).get("erro", "")
                    for m in falso.enviados[chamada_n]["messages"] if m["role"] == "tool")


def do_grupo(contexto, grupo, fornecedor=None):
    return [i for i, x in contexto.itens.items()
            if x["grupo"] == grupo and (fornecedor is None or x["fornecedor"] == fornecedor)]


# ------------------------------------------------------------------ antecipação

def test_conta_da_antecipacao():
    r = antecipar_compra(DIA("2026-07-11"), DIA("2026-07-01"), 7, 1000.0, 0.12, 0.01, DIA("2026-07-05"))
    assert r["data_original"] == DIA("2026-07-11") and r["nova_data"] == DIA("2026-07-01")
    assert r["dias_antecipados"] == 10 and r["nova_chegada"] == DIA("2026-07-08")
    assert r["custo_antecipacao"] == pytest.approx(1000 * (0.12 + 12 * 0.01) * 10 / 365)
    assert r["chega_depois_da_falta"]  # acaba em 05/07 e só chega em 08/07


def test_antecipacao_sem_dias_nao_custa_e_chegada_no_dia_nao_e_falta():
    r = antecipar_compra(DIA("2026-07-01"), DIA("2026-07-01"), 7, 1000.0, 0.12, 0.01, DIA("2026-07-08"))
    assert (r["dias_antecipados"], r["custo_antecipacao"], r["chega_depois_da_falta"]) == (0, 0.0, False)
    assert not antecipar_compra(DIA("2026-07-01"), DIA("2026-07-01"), 7, 1.0, 0, 0, None)["chega_depois_da_falta"]


def test_so_entram_proximas_dentro_do_periodo_de_revisao(contexto):
    proximas = [contexto.itens[i] for i in do_grupo(contexto, "proximas")]
    podem = [x for x in proximas if x["antecipacao"] is not None]
    assert podem and len(podem) < len(proximas)
    for x in proximas:
        dias = (x["data_limite"] - contexto.primeiro_dia).days
        assert (x["antecipacao"] is not None) == (dias < contexto.parametros.periodo_revisao_dias)
    a = podem[0]["antecipacao"]
    assert a["nova_data"] == contexto.primeiro_dia and a["dias_antecipados"] > 0
    assert a["nova_chegada"] == contexto.primeiro_dia + pd.Timedelta(days=podem[0]["lead_dias"])


def test_listar_e_detalhar_devolvem_os_dados_da_antecipacao(contexto):
    _, falso = rodar(contexto, [chamada("listar_compras", grupo="proximas", limite=5),
                                chamada("detalhar_skus", skus=["SKU-017"])], [rascunho("F01", [AGORA]), concluir()])
    listadas, detalhe = (json.loads(m["content"]) for m in falso.enviados[1]["messages"] if m["role"] == "tool")
    for item in (listadas["sugestoes"][0], detalhe["skus"][0]["sugestoes"][0]):
        assert set(item["se_antecipar"]) >= {"data_original", "nova_data", "dias_antecipados", "custo_antecipacao"}
    assert {"demanda_diaria", "prazo_dias", "estoque_atual", "ponto_pedido", "data_estoque_acaba",
            "risco"} <= set(detalhe["skus"][0])


# ------------------------------------------------------------------ rodada

def test_rodada_completa_com_todas_as_ferramentas(contexto):
    proxima = next(i for i in do_grupo(contexto, "proximas", "F01") if contexto.itens[i]["antecipacao"])
    fora = do_grupo(contexto, "fora_do_orcamento")[0]
    r, falso = rodar(
        contexto,
        [chamada("listar_compras", grupo="proximas"), chamada("detalhar_skus", skus=["SKU-015", "SKU-017"]),
         chamada("ver_pedidos_em_aberto", filtro="atrasados"),
         chamada("ver_pedidos_em_aberto", _id="p2", filtro="itens_parados"),
         chamada("listar_estoque_parado", limite=3), chamada("comparar_niveis_servico")],
        [rascunho("F01", [AGORA, proxima]), chamada("segurar_sugestao", id=fora, motivo="Fora do orçamento."),
         chamada("recomendar_nivel", cenario="nivel_em_uso", justificativa="Preserva o caixa sem aumentar a falta."), concluir()])
    assert r["status"] == "concluida" and r["chamadas"] == 2 and all(p["ok"] for p in r["passos"])
    (d,) = r["rascunhos"]
    normal, antecipada = d["itens"]
    assert normal["dias_antecipados"] == 0 and normal["chegada_prevista"] == normal["chegada_original"]
    assert antecipada["data_pedido"] == "2026-07-01" and antecipada["custo_antecipacao"] > 0
    assert antecipada["chegada_prevista"] < antecipada["chegada_original"]
    assert antecipada["quantidade_unidades"] == contexto.itens[proxima]["quantidade_unidades"]
    assert r["seguradas"][0]["id"] == fora and r["seguradas"][0]["valor"] > 0
    assert r["recomendacao"]["total"]["capital"] > 0 and r["recomendacao"]["em_uso"]


def test_mensagem_do_modelo_volta_como_veio(contexto):
    assinada = {"role": "assistant", "content": None, "campo_novo": {"x": 1}, "tool_calls": [
        chamada("listar_compras") | {"extra_content": {"google": {"thought_signature": "abc=="}}}]}
    _, falso = rodar(contexto, assinada, [rascunho("F01", [AGORA]), concluir()])
    assert falso.enviados[1]["messages"][2] == assinada


@pytest.mark.parametrize("pedido,trecho", [
    (rascunho("F01", ["SKU-999#1"]), "esse id não existe"),
    (rascunho("F02", [AGORA]), "é do fornecedor F01"),
    (rascunho("F99", [AGORA]), "Fornecedor desconhecido"),
    (rascunho("F01", [AGORA, AGORA]), "ids repetidos"),
    (rascunho("F01", [AGORA], justificativa="Comprar 180 unidades."), "tem números"),
    (rascunho("F01", [AGORA], justificativa="Atraso de ² semanas."), "tem números"),
    (rascunho("F01", [AGORA], justificativa=f"O item {AGORA} é urgente."), "tem números"),
    (rascunho("F01", [AGORA], pedido_ao_fornecedor="antecipar_entrega"), "antecipar_entrega só vale"),
    (chamada("segurar_sugestao", id=AGORA, motivo="Esperar 2 semanas."), "tem números"),
    (chamada("recomendar_nivel", cenario="outro", justificativa="Sim."), "Cenário desconhecido"),
    (chamada("detalhar_skus", skus=["SKU-001"] * 11), "um a 10"),
    (chamada("listar_compras", limite="muitas"), "número inteiro"),
    (chamada("listar_compras", limite=1.9), "número inteiro"),
    (chamada("apagar_tudo"), "Ferramenta desconhecida"),
    ({"id": "x", "type": "function", "function": {"name": "criar_rascunho", "arguments": "{ruim"}}, "JSON válido"),
])
def test_erro_volta_ao_modelo_e_ele_corrige(contexto, pedido, trecho):
    r, falso = rodar(contexto, [comparar(), pedido], [rascunho("F01", [AGORA]), posicao(), concluir()])
    assert trecho in erros_de(falso)
    assert r["status"] == "concluida" and r["chamadas"] == 2
    assert [x["ids"] for x in r["rascunhos"]] == [[AGORA]] and not r["seguradas"]


def test_sugestao_nao_entra_em_dois_rascunhos(contexto):
    r, falso = rodar(contexto, [comparar(), rascunho("F01", [AGORA]), rascunho("F01", [AGORA]),
                                chamada("segurar_sugestao", id=AGORA, motivo="Depois.")], [posicao(), concluir()])
    assert "já está em outro rascunho" in erros_de(falso) and "não pode ser segurada" in erros_de(falso)
    assert len(r["rascunhos"]) == 1


def test_fora_do_orcamento_e_cedo_demais_sao_recusados(contexto):
    fora = do_grupo(contexto, "fora_do_orcamento", "F01")[0]
    cedo = next(i for i in do_grupo(contexto, "proximas", "F01") if contexto.itens[i]["antecipacao"] is None)
    _, falso = rodar(contexto, [comparar(), rascunho("F01", [AGORA, fora])], [rascunho("F01", [AGORA, cedo])],
                     [rascunho("F01", [AGORA]), posicao(), concluir()])
    assert "não cabe no orçamento" in erros_de(falso, 1) and "cedo demais" in erros_de(falso, 2)


def test_compra_agora_esquecida_impede_concluir(contexto):
    r, falso = rodar(contexto, [concluir(), comparar()],
                     [chamada("segurar_sugestao", id=AGORA, motivo="Confirmar antes."), posicao(), concluir()])
    assert AGORA in erros_de(falso)
    assert r["status"] == "concluida" and r["seguradas"][0]["id"] == AGORA


def test_concluir_vale_depois_das_outras_chamadas_da_mesma_resposta(contexto):
    r, _ = rodar(contexto, [comparar()], [concluir(), posicao(), rascunho("F01", [AGORA])])
    assert r["status"] == "concluida" and r["chamadas"] == 2


def test_ja_aprovada_nao_e_exigida_nem_entra_de_novo():
    c = Contexto(*entradas(), ja_aprovadas={AGORA})
    r, falso = rodar(c, [comparar(), rascunho("F01", [AGORA])], [posicao(), concluir()])
    assert "já está em um rascunho aprovado" in erros_de(falso)
    assert r["status"] == "concluida" and not r["rascunhos"]


def test_segunda_compra_exige_a_primeira():
    def item(ordem):
        return {"sku": "A", "ordem": ordem, "fornecedor": "F1", "grupo": "proximas",
                "antecipacao": {"chega_depois_da_falta": False}}
    itens = {"A#1": item(1), "A#2": item(2)}

    def conferir(ids, em_rascunho=(), aprovadas=()):
        conferir_rascunho("F1", ids, "nenhum", itens, {"F1"}, set(em_rascunho), set(), set(aprovadas))

    with pytest.raises(ErroDeRegra, match="só entra se A#1"):
        conferir(["A#2"])
    conferir(["A#1", "A#2"])
    conferir(["A#2"], em_rascunho=["A#1"])
    conferir(["A#2"], aprovadas=["A#1"])


def test_antecipar_entrega_aceito_quando_chega_depois_da_falta():
    itens = {"A#1": {"sku": "A", "ordem": 1, "fornecedor": "F1", "grupo": "agora",
                     "antecipacao": {"chega_depois_da_falta": True}}}
    conferir_rascunho("F1", ["A#1"], "antecipar_entrega", itens, {"F1"}, set(), set(), set())


def test_codigos_podem_ter_numeros_nos_textos():
    codigos = {"SKU-015", "SKU-01", "F01"}
    texto_sem_numeros("SKU-015 e SKU-01 vêm de F01.", "resumo", codigos)
    for ruim in ("SKU-0155 falta.", "Faltam 3.", "Custa R$ 1.000.", "Sobe ½ ponto."):
        with pytest.raises(ErroDeRegra):
            texto_sem_numeros(ruim, "resumo", codigos)


def test_limite_de_chamadas_sem_rascunho(contexto):
    r, falso = rodar(contexto, [chamada("listar_compras")])
    assert len(falso.enviados) == r["chamadas"] == MAXIMO_CHAMADAS == 6
    assert r["status"] == "incompleta" and r["rascunhos"] == [] and "Nenhum rascunho" in r["explicacao"]


def test_chamadas_esgotadas_guardam_o_rascunho_pronto(contexto):
    r, falso = rodar(contexto, [rascunho("F01", [AGORA])], [chamada("listar_compras")])
    assert r["status"] == "incompleta" and r["chamadas"] == len(falso.enviados) == 6
    assert [x["ids"] for x in r["rascunhos"]] == [[AGORA]] and r["rascunhos"][0]["itens"][0]["valor"] > 0
    assert r["resumo"] is None and r["recomendacao"] is None
    assert "foram guardados" in r["explicacao"]
    assert "Faltou o resumo final e a posição sobre o nível de serviço." in r["explicacao"]


def test_falha_temporaria_na_ultima_chamada_nao_perde_o_rascunho(contexto):
    cinco = [[rascunho("F01", [AGORA])]] + [[chamada("listar_compras")]] * 4
    r, _ = rodar(contexto, *cinco, 503)
    assert r["status"] == "incompleta" and r["chamadas"] == 6 and len(r["rascunhos"]) == 1


# ------------------------------------------------------------------ posição sobre o nível de serviço

def test_concluir_sem_posicao_e_recusado_e_diz_o_que_falta(contexto):
    r, falso = rodar(contexto, [rascunho("F01", [AGORA]), concluir()], [comparar()], [posicao(), concluir()])
    assert "posição sobre o nível de serviço" in erros_de(falso, 1) and "comparar_niveis_servico" in erros_de(falso, 1)
    assert r["status"] == "concluida" and r["chamadas"] == 3


def test_recomendar_sem_ter_lido_os_cenarios_e_recusado(contexto):
    r, falso = rodar(contexto, [comparar(), posicao(), rascunho("F01", [AGORA])], [posicao(), concluir()])
    assert "ainda não leu os cenários" in erros_de(falso, 1) and r["status"] == "concluida"


@pytest.mark.parametrize("porque", ["Preserva o caixa.", "Reduz o risco de falta.", "É o melhor."])
def test_porque_precisa_falar_de_caixa_e_de_falta(contexto, porque):
    r, falso = rodar(contexto, [comparar()], [rascunho("F01", [AGORA]), posicao(justificativa=porque)],
                     [posicao(), concluir()])
    assert "caixa" in erros_de(falso, 2) and "faltar produto" in erros_de(falso, 2) and r["status"] == "concluida"


@pytest.mark.parametrize("cenario,manter,passo", [("nivel_em_uso", True, "Manter o atual."),
                                                  ("uniforme_0.99", False, "Cenário uniforme_0.99 recomendado.")])
def test_manter_o_atual_ou_recomendar_outro(contexto, cenario, manter, passo):
    r, _ = rodar(contexto, [comparar()], [rascunho("F01", [AGORA]), posicao(cenario), concluir()])
    gravado = "por_classe" if manter else cenario  # o id da API não muda
    assert r["recomendacao"]["cenario"] == gravado and r["recomendacao"]["em_uso"] is manter
    assert passo in [p["resumo"] for p in r["passos"]]


def test_primeira_mensagem_diz_de_quem_sao_as_proximas_listadas(contexto):
    r = contexto.resumo()
    assert r["proximas_mais_urgentes_sao_de"] == ["F01"]
    assert {x["fornecedor"] for x in r["proximas_mais_urgentes"]} == {"F01"} and r["proximas_omitidas"] == 0
    # F02 não tem compra agora: fica fora da lista, mas é contado à parte
    assert r["proximas_de_fornecedores_sem_compra_agora"] == {"F02": 2}


def test_resposta_sem_ferramenta_conta_e_e_lembrada(contexto):
    r, falso = rodar(contexto, {"role": "assistant", "content": "Olá"}, [comparar(), rascunho("F01", [AGORA])],
                     [posicao(), concluir()])
    assert r["chamadas"] == 3 and falso.enviados[1]["messages"][-1]["role"] == "user"


# ------------------------------------------------------------------ provedor

@pytest.mark.parametrize("falha", [503, httpx.ReadTimeout("x"), httpx.ConnectError("x")])
def test_uma_nova_tentativa_em_falha_temporaria(contexto, falha):
    r, falso = rodar(contexto, falha, [comparar(), rascunho("F01", [AGORA])], [posicao(), concluir()])
    assert r["status"] == "concluida" and r["chamadas"] == len(falso.enviados) == 3


@pytest.mark.parametrize("resposta,erro,tentativas", [
    (429, erros.IaLimiteAtingido, 1),
    (401, erros.IaIndisponivel, 1),
    (503, erros.IaIndisponivel, 2),
    (httpx.ReadTimeout("x"), erros.IaIndisponivel, 2),
    (httpx.Response(200, text="<html>"), erros.IaIndisponivel, 1),
    (httpx.Response(200, json={"choices": []}), erros.IaIndisponivel, 1),
    (httpx.Response(200, json={"choices": [{"message": {"tool_calls": [{"sem": "função"}]}}]}),
     erros.IaIndisponivel, 1),
])
def test_erros_do_provedor(contexto, resposta, erro, tentativas):
    falso = ModeloFalso(resposta)
    with pytest.raises(erro):
        executar(contexto, falso.cliente)
    assert len(falso.enviados) == tentativas


@pytest.mark.parametrize("troca", [{"chave": None}, {"modelo": None}, {"chave": ""}])
def test_sem_chave_ou_modelo_nao_chama(contexto, troca):
    falso = ModeloFalso(**troca)
    with pytest.raises(erros.IaNaoConfigurada):
        executar(contexto, falso.cliente)
    assert not falso.enviados


def test_cliente_da_configuracao():
    cfg = Configuracoes(_env_file=None, ia_base_url="", ia_modelo="m", ia_chave="k")
    cliente = ClienteIA.da_configuracao(cfg)
    assert cliente.url == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert "k" != str(cfg.ia_chave)  # SecretStr não aparece ao imprimir


# ------------------------------------------------------------------ o que sai da máquina

def test_nomes_observacoes_e_chave_nao_sao_enviados_nem_registrados(caplog):
    tabelas, parametros = entradas()
    skus = tabelas["skus"]
    for coluna in ("marca", "descricao", "categoria"):
        skus[coluna] = [f"SIGILO-{coluna}-{n}" for n in range(len(skus))]
    tabelas["fornecedores"]["nome_fornecedor"] = ["SIGILO-nome-A", "SIGILO-nome-B"]
    tabelas["compras"]["po_id"] = [f"SIGILO-po-{n}" for n in range(len(tabelas["compras"]))]
    for n, campanha in enumerate(parametros.campanhas):
        campanha.nome = f"SIGILO-campanha-{n}"
    acoes = {s: AcaoEstoqueParadoModelo(sku=s, status="em_analise", observacao="SIGILO-obs") for s in skus["sku"]}
    contexto = Contexto(tabelas, parametros, acoes)
    fora = do_grupo(contexto, "fora_do_orcamento")[0]
    falso = ModeloFalso(
        503,
        [chamada("listar_compras", limite=50), chamada("detalhar_skus", skus=list(skus["sku"][10:20])),
         chamada("ver_pedidos_em_aberto", filtro="itens_parados"), chamada("listar_estoque_parado"),
         chamada("comparar_niveis_servico"), chamada("segurar_sugestao", id=fora, motivo="Esperar.")],
        [rascunho("F01", [AGORA]), posicao(), concluir()])
    with caplog.at_level(logging.DEBUG):
        r = executar(contexto, falso.cliente)
    assert r["status"] == "concluida" and all(p["ok"] for p in r["passos"][1:])
    enviado = json.dumps(falso.enviados, ensure_ascii=False)
    assert "SIGILO" not in enviado and CHAVE not in enviado
    assert "SIGILO" not in caplog.text and CHAVE not in caplog.text
    assert falso.cabecalhos[0]["authorization"] == f"Bearer {CHAVE}"  # a chave só vai no cabeçalho
    assert "SIGILO" in r["rascunhos"][0]["itens"][0]["descricao"]  # fica só na cópia local


# ------------------------------------------------------------------ mensagem

def _item(**troca):
    return {"sku": "A", "marca": "M", "descricao": "D", "quantidade_unidades": 24, "caixas": 2,
            "chegada_prevista": "2026-07-08", "chega_depois_da_falta": True,
            "data_estoque_acaba": "2026-07-05"} | troca


def test_mensagem_pede_entrega_antes_do_fim_do_estoque():
    texto = montar_mensagem("F1", "Forn", "2026-07-01", "antecipar_entrega", [_item()])
    assert "2 caixa(s) com 12 (24 un)" in texto and "entrega antes de 05/07/2026" in texto
    assert "antecipar" not in montar_mensagem("F1", "Forn", "2026-07-01", "nenhum", [_item()])


@pytest.mark.parametrize("acaba", ["2026-07-01", "2026-06-28"])
def test_mensagem_nao_promete_data_impossivel(acaba):
    texto = montar_mensagem("F1", "Forn", "2026-07-01", "antecipar_entrega", [_item(data_estoque_acaba=acaba)])
    assert "o quanto antes" in texto and "antes de" not in texto.replace("o quanto antes", "")


# ------------------------------------------------------------------ o Simulador e o orçamento

def test_o_agente_recebe_o_cenario_do_simulador_e_o_criterio(contexto):
    _, falso = rodar(contexto, [comparar()], [rascunho("F01", [AGORA]), posicao(), concluir()])
    visto = json.loads(falso.enviados[1]["messages"][-1]["content"])["indicado_pelo_simulador"]
    assert visto["cenario"] == contexto.simulacao()["maior_ganho_liquido"]["id"] == "uniforme_0.99"
    assert "ganho líquido" in visto["criterio"] and not any(c.isdigit() for c in visto["criterio"])


@pytest.mark.parametrize("cenario,do_simulador", [("uniforme_0.99", None),
                                                  ("nivel_em_uso", {"A": 0.99, "B": 0.99, "C": 0.99}),
                                                  ("uniforme_0.95", {"A": 0.99, "B": 0.99, "C": 0.99})])
def test_posicao_guarda_o_que_o_simulador_indica_so_quando_difere(contexto, cenario, do_simulador):
    r, _ = rodar(contexto, [comparar()], [rascunho("F01", [AGORA]), posicao(cenario), concluir()])
    assert r["recomendacao"]["niveis_do_simulador"] == do_simulador


def test_compras_fora_vao_so_contadas_por_motivo(contexto):
    r = contexto.resumo()
    contagem = r["orcamento_90_dias"]["compras_fora_por_motivo"]
    assert set(contagem) == {"nao_cabe_no_saldo", "depende_da_compra_anterior", "margem_negativa_ou_zero"}
    assert sum(contagem.values()) == len(do_grupo(contexto, "fora_do_orcamento")) == 75
    assert contagem["nao_cabe_no_saldo"] > 0 and contagem["depende_da_compra_anterior"] > 0
    assert "motivo_orcamento" not in json.dumps(r)  # a lista não vai


# ------------------------------------------------------------------ fatos vêm do código

def risco(codigo, ident=AGORA):
    return {"id": ident, "codigo": codigo}


def test_compra_que_chega_antes_de_o_estoque_acabar(contexto):
    x = contexto.item_para_modelo(AGORA)  # SKU-015: chega dois dias antes
    assert x["chega_depois_da_falta"] is False and x["pode_antecipar_entrega"] is False
    assert [r["codigo"] for r in x["riscos"]] == ["pouca_folga_na_chegada", "prazo_varia_muito"]
    assert "chega em 08/07/2026" in x["riscos"][0]["texto"] and "10/07/2026" in x["riscos"][0]["texto"]


def test_risco_verdadeiro_leva_o_texto_do_codigo_e_vira_o_principal(contexto):
    escolhido = risco("pouca_folga_na_chegada") | {"texto": "Texto que a IA inventou."}
    r, _ = rodar(contexto, [comparar()], [rascunho("F01", [AGORA], riscos=[escolhido]), posicao(),
                                          chamada("concluir", resumo="Pedido preparado.",
                                                  principal_risco=risco("pouca_folga_na_chegada"))])
    (gravado,) = r["rascunhos"][0]["riscos"]
    assert gravado == {"id": AGORA, "sku": "SKU-015", "codigo": "pouca_folga_na_chegada",
                       "texto": contexto.item_para_modelo(AGORA)["riscos"][0]["texto"]}
    principal, orcamento = r["resumo_do_app"]
    assert principal == f"Principal risco, na escolha do agente: SKU-015. {gravado['texto']}"
    assert orcamento.startswith("75 compras ficaram fora do orçamento: 17 não cabem no saldo, 58 dependem")
    assert "margem zero" not in orcamento and r["passos"][-1]["frases_do_app"] == r["resumo_do_app"]


@pytest.mark.parametrize("falso_risco", [risco("chega_depois_da_falta"), risco("fornecedor_com_atraso"),
                                         risco("inventado"), risco("prazo_varia_muito", "SKU-017#1"),
                                         "O fornecedor pode atrasar."])
def test_risco_que_nao_vale_e_recusado(contexto, falso_risco):
    r, falso = rodar(contexto, [comparar()], [rascunho("F01", [AGORA], riscos=[falso_risco])],
                     [rascunho("F01", [AGORA]), posicao(), concluir()])
    assert "risco" in erros_de(falso, 2)
    assert r["status"] == "concluida" and r["rascunhos"][0]["riscos"] == []
    assert r["resumo_do_app"][0] == "Nenhum risco foi apontado nos pedidos."


@pytest.mark.parametrize("principal", [None, risco("fornecedor_com_atraso")])
def test_principal_risco_tem_de_ser_um_dos_usados(contexto, principal):
    args = {"resumo": "Feito."} | ({"principal_risco": principal} if principal else {})
    usar = rascunho("F01", [AGORA], riscos=[risco("prazo_varia_muito")])
    r, falso = rodar(contexto, [comparar()], [usar, posicao(), chamada("concluir", **args)],
                     [chamada("concluir", resumo="Feito.", principal_risco=risco("prazo_varia_muito"))])
    assert "principal_risco" in erros_de(falso, 2) and r["status"] == "concluida"


def test_compra_antecipada_usa_as_datas_da_antecipacao(contexto):
    x = contexto.itens["SKU-017#1"]
    a = x["antecipacao"]
    assert a["dias_antecipados"] > 0
    folga = dict(x, data_estoque_acaba=a["nova_chegada"] + pd.Timedelta(days=2))
    (achado,) = [r for r in riscos_da_compra(folga, 10, 1, False) if r["codigo"] == "pouca_folga_na_chegada"]
    assert f"{a['nova_chegada']:%d/%m/%Y}" in achado["texto"]
    assert f"{x['chegada_prevista']:%d/%m/%Y}" not in achado["texto"]


def test_demais_riscos_e_limites(contexto):
    base = contexto.itens[AGORA]
    acaba = base["antecipacao"]["nova_chegada"] + pd.Timedelta(days=4)
    item = dict(base, ordem=2, data_estoque_acaba=acaba,
                alertas=["lote_minimo_acima_da_cobertura", "pouco_historico"])
    assert [r["codigo"] for r in riscos_da_compra(item, 10, 2.9, True)] == [
        "fornecedor_com_atraso", "depende_da_compra_anterior", "lote_minimo_alto", "pouco_historico"]
    textos = {r["codigo"]: r["texto"] for r in riscos_da_compra(item, 10, 2.9, True)}
    assert textos["lote_minimo_alto"] == "O mínimo de compra é muito para o quanto o produto vende."
    assert riscos_da_compra(dict(base, data_estoque_acaba=None), 10, 2.9, False) == []


@pytest.mark.parametrize("texto", ["O estoque acaba antes da chegada prevista.", "O estoque vai zerar logo.",
                                   "Acaba o estoque se esperar.", "A entrega chega depois do necessário."])
def test_justificativa_nao_afirma_quando_o_estoque_acaba(contexto, texto):
    r, falso = rodar(contexto, [comparar()], [rascunho("F01", [AGORA], justificativa=texto)],
                     [rascunho("F01", [AGORA]), posicao(), concluir()])
    assert "afirma quando o estoque acaba" in erros_de(falso, 2) and r["status"] == "concluida"


def test_comparacao_escrita_pelo_codigo_quando_difere_do_simulador(contexto):
    r, _ = rodar(contexto, [comparar()], [rascunho("F01", [AGORA]), posicao(), concluir()])
    linhas = r["recomendacao"]["comparacao_com_o_simulador"]
    assert "99% para todos" in linhas[0]
    assert linhas[1:] == [
        "Capital parado no estoque de segurança (enquanto o nível valer): R$ 7.613,42 a menos.",
        "Margem perdida estimada em 90 dias: R$ 680,47 a mais.",
        "Ganho líquido estimado por ano, em relação a 90% para todos: R$ 932,47 a menos."]
    r, _ = rodar(contexto, [comparar()], [rascunho("F01", [AGORA]), posicao("uniforme_0.99"), concluir()])
    assert r["recomendacao"]["comparacao_com_o_simulador"] == []
