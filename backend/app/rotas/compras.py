from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.dependencias import obter_sessao
from app.esquemas.compras import ComprasSugeridas, Grupo
from app.rotas.comum import ERRO_409, ERRO_422, Classe
from app.servicos import listagens, planilha

roteador = APIRouter(tags=["compras"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@roteador.get("/compras-sugeridas", summary="Plano de compras", response_model=ComprasSugeridas,
              responses={**ERRO_409, **ERRO_422})
def compras_sugeridas(fornecedor: str | None = None, categoria: str | None = None, classe: Classe | None = None,
                      grupo: Grupo | None = None, sessao: Session = Depends(obter_sessao)):
    """Plano de compras de 90 dias. Os filtros valem DEPOIS do orçamento: não mudam o que foi aprovado.
    `totais` é o geral; `totais_filtro` só das linhas mostradas."""
    return listagens.compras(sessao, fornecedor=fornecedor, categoria=categoria, classe=classe, grupo=grupo)


@roteador.get("/compras-sugeridas/planilha", summary="Baixar o plano em planilha", responses={200: {"content": {XLSX: {}}}, **ERRO_409})
def planilha_de_compras(sessao: Session = Depends(obter_sessao)):
    """Planilha .xlsx com o plano completo (sem filtros)."""
    conteudo, data_ref = planilha.gerar(sessao)
    nome = f"plano_de_compras_{data_ref:%Y-%m-%d}.xlsx"
    return Response(conteudo, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{nome}"'})
