"""Quais compras já estão em um pedido aprovado. Um pedido aprovado só se liga às sugestões enquanto os
dados e os parâmetros são os mesmos de quando foi preparado: é a regra do agente, usada também pelas telas."""
import hashlib
from typing import NamedTuple

import pandas as pd
from sqlalchemy.orm import Session

from app.esquemas.parametros import Parametros
from app.repositorios import agente_repo
from app.servicos.entradas import Escopo


class Aprovadas(NamedTuple):
    ids: frozenset[str] = frozenset()  # SKU#ordem, com os dados e parâmetros atuais
    pedidos_antes_da_mudanca: int = 0  # aprovados que já não dá para ligar às sugestões


def assinar(tabelas: dict[str, pd.DataFrame], parametros: Parametros) -> str:
    resumo = hashlib.sha256()
    for nome in sorted(tabelas):
        colunas = sorted(tabelas[nome].columns)
        resumo.update(nome.encode())
        resumo.update(tabelas[nome][colunas].sort_values(colunas).to_csv(index=False).encode())
    resumo.update(parametros.model_dump_json().encode())
    return resumo.hexdigest()


def do_espaco(sessao: Session, escopo: Escopo, tabelas: dict, parametros: Parametros) -> Aprovadas:
    if not agente_repo.contar_aprovados(sessao, escopo.espaco_id):
        return Aprovadas()  # sem aprovados, não vale o custo de assinar os dados
    assinatura = assinar(tabelas, parametros)
    return Aprovadas(frozenset(agente_repo.ids_aprovados(sessao, escopo.espaco_id, assinatura)),
                     agente_repo.contar_aprovados(sessao, escopo.espaco_id, fora_da_assinatura=assinatura))
