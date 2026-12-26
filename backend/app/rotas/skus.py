from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao, obter_visitante
from app.esquemas.skus import DetalheSku, SkuResumo
from app.fila import NA_FILA
from app.rotas.comum import ERRO_404, ERRO_409, ERRO_422
from app.servicos import sku_detalhe
from app.servicos.espacos import Visitante

roteador = APIRouter(tags=["SKUs"])


@roteador.get("/skus", dependencies=[NA_FILA], summary="Listar SKUs", response_model=list[SkuResumo], responses=ERRO_409)
def listar_skus(sessao: Session = Depends(obter_sessao),
                visitante: Visitante = Depends(obter_visitante)):
    """Lista curta e completa (a busca fica no frontend). Só precisa dos dados carregados."""
    return sku_detalhe.listar_skus(sessao, visitante.escopo)


@roteador.get("/skus/{sku}", dependencies=[NA_FILA], summary="Detalhe de um SKU", response_model=DetalheSku, responses={**ERRO_404, **ERRO_409, **ERRO_422})
def detalhe_do_sku(sku: str, periodo: Literal["90d", "historico"] = "90d", sessao: Session = Depends(obter_sessao),
                   visitante: Visitante = Depends(obter_visitante)):
    """Passo a passo do cálculo, situação do estoque, sugestões e série diária (90 dias ou todo o histórico)."""
    return sku_detalhe.calcular(sessao, visitante.escopo, sku, periodo)
