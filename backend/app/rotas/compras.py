from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao, obter_visitante
from app.esquemas.compras import ComprasSugeridas, Grupo
from app.fila import NA_FILA
from app.rotas.comum import ERRO_409, ERRO_422, Classe
from app.servicos import listagens, planilha
from app.servicos.espacos import Visitante

roteador = APIRouter(tags=["compras"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@roteador.get("/compras-sugeridas", dependencies=[NA_FILA], summary="Plano de compras", response_model=ComprasSugeridas,
              responses={**ERRO_409, **ERRO_422})
def compras_sugeridas(fornecedor: str | None = None, categoria: str | None = None, classe: Classe | None = None,
                      grupo: Grupo | None = None, sessao: Session = Depends(obter_sessao),
                      visitante: Visitante = Depends(obter_visitante)):
    """Plano de compras de 90 dias. Os filtros valem DEPOIS do orçamento: não mudam o que cabe no orçamento.
    `totais` é o geral; `totais_filtro` só das linhas mostradas."""
    return listagens.compras(sessao, visitante.escopo, fornecedor=fornecedor, categoria=categoria, classe=classe, grupo=grupo)


@roteador.get("/compras-sugeridas/planilha", dependencies=[NA_FILA], summary="Baixar o plano em planilha", responses={200: {"content": {XLSX: {}}}, **ERRO_409})
def planilha_de_compras(sessao: Session = Depends(obter_sessao),
                        visitante: Visitante = Depends(obter_visitante)):
    """Planilha .xlsx com o plano completo (sem filtros)."""
    conteudo, data_ref = planilha.gerar(sessao, visitante.escopo)
    nome = f"plano_de_compras_{data_ref:%Y-%m-%d}.xlsx"
    return Response(conteudo, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{nome}"'})
