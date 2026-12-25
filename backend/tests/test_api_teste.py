"""A API dos testes de navegador só aceita uma IA falsa na própria máquina."""
import pytest

from scripts.api_teste import VALORES_DE_TESTE, valores_da_ia_falsa


def test_sem_a_variavel_a_ia_continua_desligada():
    assert valores_da_ia_falsa("") == {}
    assert (VALORES_DE_TESTE["IA_CHAVE"], VALORES_DE_TESTE["IA_MODELO"],
            VALORES_DE_TESTE["IA_PERMITIR_DADOS_PROPRIOS"]) == ("", "", "false")


@pytest.mark.parametrize("endereco", ["http://127.0.0.1:8002/v1/", "http://localhost:8002/v1/"])
def test_aceita_so_a_propria_maquina(endereco):
    valores = valores_da_ia_falsa(endereco)
    assert valores["IA_BASE_URL"] == endereco
    assert (valores["IA_MODELO"], valores["IA_CHAVE"]) == ("modelo-falso", "chave-falsa")


@pytest.mark.parametrize("endereco", [
    "https://127.0.0.1:8002/v1/",
    "http://generativelanguage.googleapis.com/v1beta/openai/",
    "http://127.0.0.1.exemplo.com/v1/",
    "http://localhost.exemplo.com/v1/",
    "http://localhost@exemplo.com/v1/",
    "http://alguem@127.0.0.1/v1/",
    "http://exemplo.com#@127.0.0.1/v1/",
    "http://exemplo.com\\@127.0.0.1/v1/",
    "http://0.0.0.0:8002/v1/",
    "127.0.0.1:8002",
    "file:///tmp/x",
])
def test_recusa_o_resto(endereco):
    with pytest.raises(SystemExit):
        valores_da_ia_falsa(endereco)
