from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao
from app.esquemas.skus import DetalheSku, SkuResumo
from app.rotas.comum import ERRO_404, ERRO_409, ERRO_422
from app.servicos import sku_detalhe

roteador = APIRouter(tags=["SKUs"])


@roteador.get("/skus", summary="Listar SKUs", response_model=list[SkuResumo], responses=ERRO_409)
def listar_skus(sessao: Session = Depends(obter_sessao)):
    """Lista curta e completa (a busca fica no frontend). Só precisa dos dados carregados."""
    return sku_detalhe.listar_skus(sessao)


@roteador.get("/skus/{sku}", summary="Detalhe de um SKU", response_model=DetalheSku, responses={**ERRO_404, **ERRO_409, **ERRO_422})
def detalhe_do_sku(sku: str, periodo: Literal["90d", "historico"] = "90d", sessao: Session = Depends(obter_sessao)):
    """Passo a passo do cálculo, situação do estoque, sugestões e série diária (90 dias ou todo o histórico)."""
    return sku_detalhe.calcular(sessao, sku, periodo)
