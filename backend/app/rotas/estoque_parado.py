from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao
from app.esquemas.estoque_parado import DecisaoEntrada, DecisaoSalva, EstoqueParado
from app.esquemas.visao_geral import MotivoParado
from app.rotas.comum import ERRO_403, ERRO_404, ERRO_409, ERRO_422, Classe
from app.servicos import listagens

roteador = APIRouter(tags=["estoque parado"])


@roteador.get("/estoque-parado", summary="Itens parados", response_model=EstoqueParado,
              responses={**ERRO_409, **ERRO_422})
def estoque_parado(fornecedor: str | None = None, categoria: str | None = None, classe: Classe | None = None,
                   motivo: MotivoParado | None = None, decisao: Literal["para_decidir", "decididos"] | None = None,
                   sessao: Session = Depends(obter_sessao)):
    """Itens parados, com a decisão de cada um. `para_decidir` = pendente + em_analise."""
    return listagens.estoque_parado(sessao, fornecedor=fornecedor, categoria=categoria, classe=classe,
                                    motivo=motivo, decisao=decisao)


@roteador.put("/estoque-parado/{sku}", summary="Gravar decisão de um item", response_model=DecisaoSalva, responses={**ERRO_403, **ERRO_404, **ERRO_409, **ERRO_422})
def decidir(sku: str, decisao: DecisaoEntrada, sessao: Session = Depends(obter_sessao)):
    """Grava status e observação de qualquer SKU do cadastro. As decisões sobrevivem a novos envios de dados."""
    return listagens.salvar_decisao(sessao, sku, decisao.status, decisao.observacao)
