"""Pedaços comuns às rotas: respostas de erro documentadas e os filtros de lista."""
from typing import Literal

from app.esquemas.base import ErroApi

ERRO_404 = {404: {"model": ErroApi, "description": "SKU não encontrado no cadastro"}}
ERRO_409 = {409: {"model": ErroApi, "description": "dados_nao_carregados, parametros_ausentes ou parametros_fora_dos_limites"}}
ERRO_422 = {422: {"model": ErroApi, "description": "entrada_invalida: detalhes = lista de {campo, motivo}"}}
ERRO_403 = {403: {"model": ErroApi, "description": "origem_nao_permitida"}}
Classe = Literal["A", "B", "C"]
