from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import obter_configuracoes
from app.dados import exemplo
from app.dados.leitor import ARQUIVOS
from app.dependencias import obter_sessao, obter_visitante
from app.erros_api import ArquivoGrande, ArquivosInvalidos
from app.esquemas.base import ErroApi
from app.esquemas.situacao import ArquivoComErros, UltimaCarga
from app.fila import ENVIO_UNICO, NA_FILA
from app.rotas.comum import ERRO_403
from app.servicos import envio, espacos
from app.servicos.espacos import Visitante

roteador = APIRouter(tags=["dados"])

RESPOSTAS = {
    **ERRO_403,
    413: {"model": ErroApi, "description": "arquivo_grande_demais"},
    409: {"model": ErroApi, "description": "envio_em_andamento"},
    503: {"model": ErroApi, "description": "limite_de_espacos"},
    422: {"model": ErroApi, "description": "arquivos_invalidos: detalhes = lista dos 5 arquivos "
                                           "(ArquivoComErros); o banco não é alterado. "
                                           "Ou entrada_invalida, se o formulário vier malformado"},
}


def _ler(arquivo: UploadFile | None, nome: str, limite_mb: int) -> bytes | None:
    if arquivo is None:
        return None
    limite = limite_mb * 1024 * 1024
    conteudo = arquivo.file.read(limite + 1)
    if len(conteudo) > limite:
        raise ArquivoGrande(ARQUIVOS[nome][0], limite_mb)
    return conteudo


@roteador.post("/dados", dependencies=[ENVIO_UNICO, NA_FILA], summary="Enviar os 5 CSVs", response_model=UltimaCarga, responses=RESPOSTAS)
def enviar_dados(
    skus: UploadFile | None = File(None, description="skus.csv"),
    vendas: UploadFile | None = File(None, description="vendas_diarias.csv"),
    estoque: UploadFile | None = File(None, description="estoque_diario.csv"),
    compras: UploadFile | None = File(None, description="compras.csv"),
    fornecedores: UploadFile | None = File(None, description="fornecedores.csv"),
    sessao: Session = Depends(obter_sessao),
                 visitante: Visitante = Depends(obter_visitante),
):
    """Recebe os 5 CSVs (todos de novo, a cada envio) e passa a usá-los neste espaço. Com qualquer erro, nada muda.
    Os arquivos não são guardados. Parâmetros e decisões já gravados continuam."""
    limite = obter_configuracoes().max_upload_mb
    enviados = {"skus": skus, "vendas": vendas, "estoque": estoque, "compras": compras, "fornecedores": fornecedores}
    conteudos = {}
    for nome, arquivo in enviados.items():
        lido = _ler(arquivo, nome, limite)
        if lido is not None:
            conteudos[ARQUIVOS[nome][0]] = lido
    espacos.limpar_vencidos(sessao, visitante.cfg)
    resultado = envio.enviar(sessao, visitante, conteudos)
    if not resultado.ok:
        raise ArquivosInvalidos([ArquivoComErros.model_validate(_sem_arquivo(a)).model_dump() for a in resultado.arquivos])
    return resultado.registro


@roteador.post("/dados/exemplo", dependencies=[ENVIO_UNICO, NA_FILA], summary="Carregar a demonstração",
               response_model=UltimaCarga,
               responses={**ERRO_403, 409: {"model": ErroApi, "description": "dados_ja_carregados ou envio_em_andamento"},
                          503: {"model": ErroApi, "description": "limite_de_espacos"}})
def carregar_demonstracao(sessao: Session = Depends(obter_sessao), visitante: Visitante = Depends(obter_visitante)):
    """Carrega os CSVs fictícios neste espaço, pelo mesmo caminho do envio. Só vale para quem não tem dados.
    Os parâmetros de exemplo são gravados junto, se o visitante ainda não tiver parâmetros."""
    espacos.limpar_vencidos(sessao, visitante.cfg)
    resultado = envio.enviar(sessao, visitante, exemplo.ler_csvs(), demonstracao=exemplo.PARAMETROS)
    if not resultado.ok:  # só com o zip estragado
        raise RuntimeError("Os dados de demonstração não passaram na validação.")
    return resultado.registro


@roteador.get("/dados/exemplo", summary="Baixar os arquivos de exemplo", response_class=FileResponse,
              responses={200: {"content": {"application/zip": {}}}})
def baixar_exemplo():
    """O mesmo zip da demonstração: os 5 CSVs fictícios, que servem de modelo, e o LEIA-ME."""
    return FileResponse(exemplo.caminho_do_zip(), media_type="application/zip", filename=exemplo.NOME_DO_ZIP)


def _sem_arquivo(a: dict) -> dict:
    """Os erros dentro de cada arquivo não repetem o nome do arquivo."""
    return a | {"erros": [{"linha": e.linha, "campo": e.campo, "motivo": e.motivo, "como_corrigir": e.como_corrigir}
                          for e in a["erros"]]}
