"""O nível de serviço em uso, como o agente o vê e como a justificativa dele é conferida."""
import json

import pytest

from app.agente.contexto import Contexto
from app.agente.execucao import executar
from app.agente.regras import contradicao_do_nivel
from app.agente.riscos import nome_dos_niveis
from tests.modelo_falso import ModeloFalso, comparar, concluir, posicao, rascunho
from tests.test_agente import AGORA, entradas, erros_de

TODOS_99 = {"A": 0.99, "B": 0.99, "C": 0.99}
POR_CLASSE = {"A": 0.98, "B": 0.95, "C": 0.9}


def contexto_com(niveis):
    tabelas, parametros = entradas()
    return Contexto(tabelas, parametros.model_copy(
        update={"nivel_servico": parametros.nivel_servico.model_copy(update=niveis)}))


@pytest.fixture(scope="module")
def uniforme():
    return contexto_com(TODOS_99)


@pytest.fixture(scope="module")
def por_classe():
    return contexto_com(POR_CLASSE)


def rodar(contexto, *posicoes):
    """Compara, monta o rascunho e tenta cada posição em uma resposta; a última conclui."""
    respostas = [[comparar()], [rascunho("F01", [AGORA]), posicoes[0]]]
    respostas += [[p] for p in posicoes[1:]]
    respostas[-1] = respostas[-1] + [concluir()]
    falso = ModeloFalso(*respostas)
    return executar(contexto, falso.cliente), falso


def visto_pelo_modelo(falso) -> dict:
    return json.loads(falso.enviados[1]["messages"][-1]["content"])


@pytest.mark.parametrize("fixture,niveis,quantos", [("uniforme", TODOS_99, 4), ("por_classe", POR_CLASSE, 5)])
def test_cenario_em_uso_vai_com_o_nome_dos_niveis_e_sem_repeticao(request, fixture, niveis, quantos):
    contexto = request.getfixturevalue(fixture)
    _, falso = rodar(contexto, posicao("nivel_em_uso"))
    visto = visto_pelo_modelo(falso)
    ids = [c["cenario"] for c in visto["cenarios"]]
    (em_uso,) = [c for c in visto["cenarios"] if c["em_uso"]]
    assert em_uso["cenario"] == "nivel_em_uso" and em_uso["nome"] == nome_dos_niveis(niveis)
    assert len(ids) == quantos and [c["niveis"] for c in visto["cenarios"]].count(niveis) == 1
    assert visto["indicado_pelo_simulador"]["cenario"] in ids
    assert "por_classe" not in json.dumps(falso.enviados)
    assert contexto.simulacao()["em_uso"] == "por_classe"  # a API e o Simulador não mudam


def test_indicado_igual_ao_em_uso_aponta_para_o_em_uso(uniforme):
    _, falso = rodar(uniforme, posicao("nivel_em_uso"))
    assert uniforme.simulacao()["maior_ganho_liquido"]["id"] in ("uniforme_0.99", "por_classe")
    assert visto_pelo_modelo(falso)["indicado_pelo_simulador"]["cenario"] == "nivel_em_uso"


@pytest.mark.parametrize("fixture,niveis", [("uniforme", TODOS_99), ("por_classe", POR_CLASSE)])
def test_manter_guarda_o_id_da_api(request, fixture, niveis):
    r, _ = rodar(request.getfixturevalue(fixture), posicao("nivel_em_uso"))
    x = r["recomendacao"]
    assert (x["cenario"], x["em_uso"], x["niveis"], x["niveis_em_uso"]) == ("por_classe", True, niveis, niveis)
    assert x["justificativa_do_app"] is False


def test_recomendar_troca(uniforme):
    r, _ = rodar(uniforme, posicao("uniforme_0.95", "Libera caixa, com mais risco de falta."))
    x = r["recomendacao"]
    assert x["em_uso"] is False and x["niveis_em_uso"] == TODOS_99 and x["niveis"] == dict.fromkeys("ABC", 0.95)


@pytest.mark.parametrize("cenario", ["inventado", "por_classe", "uniforme_0.99"])
def test_cenario_que_o_modelo_nao_viu_e_recusado(uniforme, cenario):
    r, falso = rodar(uniforme, posicao(cenario), posicao("nivel_em_uso"))
    assert "Cenário desconhecido" in erros_de(falso, 2) and "nivel_em_uso" in erros_de(falso, 2)
    assert r["recomendacao"]["em_uso"] and r["status"] == "concluida"


ERRADA = "Mantemos o cenário por classe, que equilibra o caixa e o risco de falta."


def test_contradicao_uma_vez_o_modelo_corrige(uniforme):
    certa = "Manter o nível em uso equilibra o caixa e o risco de falta."
    r, falso = rodar(uniforme, posicao("nivel_em_uso", ERRADA), posicao("nivel_em_uso", certa))
    assert "contradiz" in erros_de(falso, 2) and "por classe" in erros_de(falso, 2)
    assert r["recomendacao"]["justificativa"] == certa and r["recomendacao"]["justificativa_do_app"] is False


def test_contradicao_duas_vezes_o_codigo_escreve(uniforme):
    r, falso = rodar(uniforme, posicao("nivel_em_uso", ERRADA), posicao("nivel_em_uso", ERRADA))
    x = r["recomendacao"]
    assert r["status"] == "concluida" and x["em_uso"] and x["justificativa_do_app"] is True
    assert "por classe" not in x["justificativa"] and "99% para todos" in x["justificativa"]
    assert "R$" in x["justificativa"]


def test_contradicao_duas_vezes_em_uma_troca(uniforme):
    errada = "Mantemos o nível atual para preservar o caixa sem elevar o risco de falta."
    r, _ = rodar(uniforme, posicao("uniforme_0.95", errada), posicao("uniforme_0.95", errada))
    x = r["recomendacao"]
    assert x["justificativa_do_app"] and "trocar 99% para todos por 95% para todos" in x["justificativa"]
    assert "a menos" in x["justificativa"] and "a mais" in x["justificativa"]


# (texto, níveis escolhidos iguais, níveis em uso iguais, manter)
@pytest.mark.parametrize("texto,iguais,em_uso_iguais,manter", [
    ("Mantemos o cenário por classe.", True, True, True),
    ("O nível por classe protege melhor o caixa.", True, False, False),
    ("Recomendo mudar o nível para reduzir a falta.", True, True, True),
    ("Vamos trocar de cenário.", False, False, True),
    ("Trocar para um nível mais alto protege contra a falta.", True, True, True),
    ("Mantemos o nível atual.", True, False, False),
    ("Recomendo manter o cenário em uso.", True, True, False),
    ("Manter o nível atual equilibra caixa e falta.", False, False, False),
])
def test_frases_que_contradizem(texto, iguais, em_uso_iguais, manter):
    assert contradicao_do_nivel(texto, iguais, em_uso_iguais, manter)


@pytest.mark.parametrize("texto,iguais,em_uso_iguais,manter", [
    ("Manter o nível por classe equilibra caixa e falta.", False, False, True),
    ("Trocar o nível por classe por um só para todos reduz a falta.", True, False, False),
    ("Um nível único protege mais do que o atual por classe.", True, False, False),
    ("Não recomendo mudar o nível: o caixa ficaria preso.", True, True, True),
    ("Em vez de trocar de cenário, vale segurar o caixa.", True, True, True),
    ("Subir o nível prenderia mais caixa sem reduzir muito a falta.", True, True, True),
    ("A demanda pode mudar, e o nível em uso cobre o risco de falta.", True, True, True),
    ("Manter o atual deixa mais risco de falta; um nível mais alto compensa o caixa.", True, True, False),
    ("Preserva o caixa e mantém o risco de falta sob controle.", True, True, False),
    ("Não vale manter o nível atual, que prende caixa demais.", True, True, False),
])
def test_frases_corretas_passam(texto, iguais, em_uso_iguais, manter):
    assert contradicao_do_nivel(texto, iguais, em_uso_iguais, manter) is None
