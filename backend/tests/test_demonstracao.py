"""Demonstração com os dados fictícios do repositório. Só o estoque_teste."""
import pytest
from sqlalchemy import func, select

from app.banco import criar_fabrica_sessoes
from app.dados import exemplo
from app.dados.leitor import ARQUIVOS
from app.esquemas.parametros import Parametros
from app.modelos import (CampanhaModelo, ConjuntoDadosModelo, EspacoModelo, ParametrosModelo, SkuModelo,
                         UltimaCargaModelo)
from app.repositorios import parametros_repo
from tests.auxiliares_api import (arquivos_de_exemplo, arquivos_recortados, configurar, criar_cliente,
                                  outro_visitante, parametros_de_exemplo)


@pytest.fixture
def cliente(motor_teste):
    return criar_cliente(motor_teste)


def ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def demonstrar(cliente, status=200):
    return ok(cliente.post("/api/dados/exemplo"), status)


def situacao(cliente):
    return ok(cliente.get("/api/situacao"))


def contagens(motor):
    with criar_fabrica_sessoes(motor)() as s:
        return [s.scalar(select(func.count()).select_from(t)) for t in
                (EspacoModelo, ConjuntoDadosModelo, SkuModelo, ParametrosModelo, CampanhaModelo, UltimaCargaModelo)]


def test_zip_e_parametros_sao_os_do_gerador():
    assert set(exemplo.ler_csvs()) == {arquivo for arquivo, _ in ARQUIVOS.values()}
    assert exemplo.PARAMETROS == Parametros.model_validate(parametros_de_exemplo())


def test_do_zero_ate_a_visao_geral(cliente):
    carga = demonstrar(cliente)
    assert [a["arquivo"] for a in carga["arquivos"]] == [arquivo for arquivo, _ in ARQUIVOS.values()]
    s = situacao(cliente)
    assert s["tem_dados"] and s["tem_parametros"] and s["demonstracao"] and not s["parametros_de_exemplo"]
    assert s["skus"] == 30
    assert ok(cliente.get("/api/parametros"))["orcamento_90_dias"] == 250000
    ok(cliente.get("/api/visao-geral"))


def test_parametros_que_ja_existiam_ficam(cliente):
    ok(cliente.put("/api/parametros", json=parametros_de_exemplo(orcamento_90_dias=1234)))
    demonstrar(cliente)
    assert ok(cliente.get("/api/parametros"))["orcamento_90_dias"] == 1234


@pytest.mark.parametrize("origem", ["demonstracao", "envio"])
def test_409_quando_ja_ha_dados(cliente, motor_teste, origem):
    if origem == "demonstracao":
        demonstrar(cliente)
    else:
        ok(cliente.post("/api/dados", files=arquivos_recortados()))
    antes = situacao(cliente), contagens(motor_teste)
    assert demonstrar(cliente, 409)["codigo"] == "dados_ja_carregados"
    assert (situacao(cliente), contagens(motor_teste)) == antes


@pytest.mark.parametrize("tinha_espaco", [False, True])
def test_falha_no_meio_nao_grava_nada(cliente, motor_teste, monkeypatch, tinha_espaco):
    if tinha_espaco:  # espaço sem dados e sem parâmetros: o envio passa pela trava
        ok(cliente.put("/api/parametros", json=parametros_de_exemplo()))
        with criar_fabrica_sessoes(motor_teste)() as s:
            s.execute(CampanhaModelo.__table__.delete())
            s.execute(ParametrosModelo.__table__.delete())
            s.commit()
    antes = contagens(motor_teste)

    def falhar(*_):
        raise RuntimeError("falha no meio")

    # os dados já foram gravados na transação quando os parâmetros falham
    monkeypatch.setattr(parametros_repo, "salvar_parametros", falhar)
    assert demonstrar(cliente, 500)["codigo"] == "erro_interno"
    assert contagens(motor_teste) == antes
    monkeypatch.undo()
    demonstrar(cliente)  # a trava foi solta


def test_dois_visitantes_nao_se_misturam(cliente):
    outro = outro_visitante(cliente)
    demonstrar(cliente)
    assert not situacao(outro)["tem_dados"]
    ok(outro.post("/api/dados", files=arquivos_recortados()))
    assert (situacao(cliente)["skus"], situacao(cliente)["demonstracao"]) == (30, True)
    assert (situacao(outro)["skus"], situacao(outro)["demonstracao"]) == (8, False)
    assert cliente.delete("/api/espaco").status_code == 204
    assert situacao(outro)["skus"] == 8


def test_a_marca_some_no_envio_proprio_e_os_parametros_sao_avisados(cliente):
    demonstrar(cliente)
    ok(cliente.post("/api/dados", files=arquivos_de_exemplo()))
    s = situacao(cliente)
    assert not s["demonstracao"] and s["parametros_de_exemplo"]
    ok(cliente.post("/api/dados", files=arquivos_recortados()))  # continua até alguém conferir
    assert situacao(cliente)["parametros_de_exemplo"]
    ok(cliente.put("/api/parametros", json=parametros_de_exemplo()))  # salvar é conferir
    assert not situacao(cliente)["parametros_de_exemplo"]


def test_sem_aviso_para_parametros_proprios(cliente):
    demonstrar(cliente)
    ok(cliente.put("/api/parametros", json=parametros_de_exemplo(orcamento_90_dias=999)))
    assert situacao(cliente)["demonstracao"]
    ok(cliente.post("/api/dados", files=arquivos_recortados()))
    assert not situacao(cliente)["parametros_de_exemplo"]


def test_limite_de_espacos_vale_para_a_demonstracao(cliente, motor_teste):
    configurar(cliente, limite_espacos_com_dados=1)
    demonstrar(cliente)
    antes = contagens(motor_teste)
    assert demonstrar(outro_visitante(cliente), 503)["codigo"] == "limite_de_espacos"
    assert contagens(motor_teste) == antes


def test_origem_de_fora_e_recusada(cliente):
    r = cliente.post("/api/dados/exemplo", headers={"Origin": "https://outro.exemplo"})
    assert r.status_code == 403


def test_baixar_entrega_o_mesmo_zip_sem_criar_nada(cliente, motor_teste):
    r = cliente.get("/api/dados/exemplo")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    assert 'filename="dados_ficticios.zip"' in r.headers["content-disposition"]
    assert r.content == exemplo.caminho_do_zip().read_bytes()
    assert "set-cookie" not in r.headers and contagens(motor_teste) == [0] * 6
