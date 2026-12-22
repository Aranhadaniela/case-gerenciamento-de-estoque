"""Carrega os dados FICTÍCIOS de dados_exemplo/ no banco principal.

Uso (dentro de backend/):  python -m scripts.carregar_exemplo [--sim]

Atenção: substitui os dados, os parâmetros e as campanhas.
"""
import sys

from scripts.carregar_dados import principal
from scripts.gerar_exemplo import PASTA_PADRAO, garantir_exemplo

AVISO = "Este comando substitui também os PARÂMETROS e as CAMPANHAS. "

if __name__ == "__main__":
    # Reaproveita o mesmo fluxo da carga; o aviso extra sempre aparece e exige confirmação.
    garantir_exemplo()
    sys.exit(principal([str(PASTA_PADRAO), *sys.argv[1:]], avisos_extras=AVISO))
