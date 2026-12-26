"""Gera dados FICTÍCIOS grandes para medir memória e tempo: 500 produtos e 400 dias (200 mil linhas de estoque).

Uso (dentro de backend/):  python -m scripts.gerar_carga PASTA_DE_SAIDA
"""
import sys
from datetime import timedelta
from pathlib import Path

from scripts import gerar_exemplo as exemplo

PRODUTOS, DIAS = 500, 400


def principal(pasta: Path) -> None:
    exemplo.INICIO = exemplo.FIM - timedelta(days=DIAS - 1)
    exemplo.CENARIOS = (exemplo.CENARIOS * (PRODUTOS // len(exemplo.CENARIOS) + 1))[:PRODUTOS]
    exemplo.gerar(pasta)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Informe a pasta de saída.")
    principal(Path(sys.argv[1]))
