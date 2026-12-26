from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao, obter_visitante
from app.esquemas.estoque_parado import DecisaoEntrada, DecisaoSalva, EstoqueParado
from app.esquemas.visao_geral import MotivoParado
from app.fila import NA_FILA
from app.rotas.comum import ERRO_403, ERRO_404, ERRO_409, ERRO_422, Classe
from app.servicos import espacos, listagens
from app.servicos.espacos import Visitante

roteador = APIRouter(tags=["estoque parado"])


@roteador.get("/estoque-parado", dependencies=[NA_FILA], summary="Itens parados", response_model=EstoqueParado,
              responses={**ERRO_409, **ERRO_422})
def estoque_parado(fornecedor: str | None = None, categoria: str | None = None, classe: Classe | None = None,
                   motivo: MotivoParado | None = None, decisao: Literal["para_decidir", "decididos"] | None = None,
                   sessao: Session = Depends(obter_sessao),
                   visitante: Visitante = Depends(obter_visitante)):
    """Itens parados, com a decisão de cada um. `para_decidir` = pendente + em_analise."""
    return listagens.estoque_parado(sessao, visitante.escopo, fornecedor=fornecedor, categoria=categoria, classe=classe,
                                    motivo=motivo, decisao=decisao)


@roteador.put("/estoque-parado/{sku}", summary="Gravar decisão de um item", response_model=DecisaoSalva, responses={**ERRO_403, **ERRO_404, **ERRO_409, **ERRO_422})
def decidir(sku: str, decisao: DecisaoEntrada, sessao: Session = Depends(obter_sessao),
            visitante: Visitante = Depends(obter_visitante)):
    """Grava status e observação de qualquer SKU do cadastro. As decisões sobrevivem a novos envios de dados."""
    listagens.conferir_sku(sessao, visitante.escopo, sku)  # antes de criar o espaço
    if visitante.id is None:
        espacos.limpar_vencidos(sessao, visitante.cfg)
    escopo = visitante.materializar(sessao)
    listagens.conferir_sku(sessao, escopo, sku)
    salva = listagens.salvar_decisao(sessao, escopo, sku, decisao.status, decisao.observacao)
    visitante.confirmar()
    return salva
