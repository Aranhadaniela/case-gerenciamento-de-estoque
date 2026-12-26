"""Datas com hora saem da API com o fuso. As gravadas sem fuso são o relógio local do servidor."""
import time
from datetime import datetime, timedelta, timezone

import pytest

from app.esquemas.situacao import Espaco, UltimaCarga

pytestmark = pytest.mark.skipif(not hasattr(time, "tzset"), reason="o fuso do processo só muda no Unix")


@pytest.fixture
def servidor_em(monkeypatch):
    def mudar(fuso: str):
        monkeypatch.setenv("TZ", fuso)
        time.tzset()

    yield mudar
    monkeypatch.undo()
    time.tzset()


def carga(quando: datetime) -> str:
    return UltimaCarga(carregada_em=quando, arquivos=[], ajustes=[]).model_dump(mode="json")["carregada_em"]


# Perto da meia-noite: o dia também tem de ficar certo.
@pytest.mark.parametrize("fuso,esperado", [
    ("UTC", "2026-07-01T01:30:00Z"),
    ("America/Sao_Paulo", "2026-07-01T01:30:00-03:00"),
])
def test_data_sem_fuso_ganha_o_do_servidor(servidor_em, fuso, esperado):
    servidor_em(fuso)
    assert carga(datetime(2026, 7, 1, 1, 30)) == esperado


def test_data_que_ja_tem_fuso_nao_muda(servidor_em):
    servidor_em("America/Sao_Paulo")
    quando = datetime(2026, 7, 1, 1, 30, tzinfo=timezone(timedelta(hours=2)))
    assert carga(quando) == "2026-07-01T01:30:00+02:00"
    assert Espaco(expira_em=None, expirado=False).expira_em is None
