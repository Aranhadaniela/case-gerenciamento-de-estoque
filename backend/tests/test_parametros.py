import pytest
from pydantic import ValidationError

from app.esquemas.parametros import Parametros

BASE = {
    "orcamento_90_dias": 1000, "custo_capital_ano": 0.12, "custo_armazenagem_mes": 0.01,
    "desconto_maximo": 0.3, "nivel_servico": {"A": 0.98, "B": 0.95, "C": 0.9},
    "limite_cobertura_dias": 100, "periodo_revisao_dias": 7,
    "campanhas": [{"nome": "x", "inicio": "2025-01-01", "fim": "2025-01-05"}],
}


def com(**mudancas):
    return {**BASE, **mudancas}


def test_parametros_validos():
    assert Parametros.model_validate(BASE).nivel_servico.A == 0.98


@pytest.mark.parametrize("campo,valor", [
    ("custo_capital_ano", 1.5), ("custo_capital_ano", -0.1), ("custo_armazenagem_mes", 2),
    ("desconto_maximo", -0.01), ("orcamento_90_dias", 0), ("limite_cobertura_dias", 0),
    ("periodo_revisao_dias", 0),
])
def test_valores_fora_da_regra(campo, valor):
    with pytest.raises(ValidationError):
        Parametros.model_validate(com(**{campo: valor}))


@pytest.mark.parametrize("nivel", [0.49, 1.0, 0.9991])
def test_nivel_de_servico_fora_de_50_a_99_9(nivel):
    with pytest.raises(ValidationError):
        Parametros.model_validate(com(nivel_servico={"A": nivel, "B": 0.9, "C": 0.9}))


def test_limites_inclusivos_aceitos():
    Parametros.model_validate(com(custo_capital_ano=0, desconto_maximo=1,
                                  nivel_servico={"A": 0.5, "B": 0.999, "C": 0.9}))


def test_campanha_com_inicio_depois_do_fim():
    with pytest.raises(ValidationError):
        Parametros.model_validate(com(campanhas=[{"nome": "x", "inicio": "2025-02-01", "fim": "2025-01-01"}]))


def test_campanha_com_inicio_igual_ao_fim_nao_e_aceita():
    with pytest.raises(ValidationError):
        Parametros.model_validate(com(campanhas=[{"nome": "x", "inicio": "2025-01-01", "fim": "2025-01-01"}]))
