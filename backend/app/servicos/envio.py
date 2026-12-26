"""Envio dos CSVs de um visitante: cria um conjunto novo e apaga o anterior na mesma transação."""
from sqlalchemy.orm import Session

from app.banco import TRAVA_VAGAS, travar_transacao
from app.dados import exemplo
from app.esquemas.erros import ResultadoCarga
from app.esquemas.parametros import Parametros
from app.repositorios import carga_repo, espaco_repo, parametros_repo
from app.servicos import carga_dados, espacos
from app.servicos.excecoes import DadosJaCarregados, EnvioEmAndamento, LimiteDeEspacos
from app.servicos.espacos import Visitante


def enviar(sessao: Session, visitante: Visitante, conteudos: dict[str, bytes],
           demonstracao: Parametros | None = None) -> ResultadoCarga:
    """Com erro nos arquivos ou na gravação, nada muda (e quem não tinha espaço continua sem).

    Com `demonstracao`, os arquivos são os fictícios: só entram em um espaço sem dados, e esses parâmetros
    são gravados junto se o visitante ainda não tiver os seus."""
    if demonstracao is not None and visitante.conjunto_id is not None:
        raise DadosJaCarregados()
    if visitante.id is None:  # ninguém mais enxerga o espaço que vai nascer: não precisa de marca
        return _enviar(sessao, visitante, conteudos, None, demonstracao)
    with espacos.trava(sessao, visitante.id, "envio", EnvioEmAndamento) as dono:
        return _enviar(sessao, visitante, conteudos, dono, demonstracao)


def _marcar_carga(sessao: Session, visitante: Visitante, conjunto_id: int, anterior: int | None,
                  demonstracao: Parametros | None) -> None:
    """Dentro da transação do envio, antes de apagar o conjunto anterior."""
    atuais = parametros_repo.obter_parametros(sessao, visitante.id)
    if demonstracao is not None:
        carga_repo.marcar(sessao, conjunto_id, carga_repo.DEMONSTRACAO)
        if atuais is None:
            parametros_repo.salvar_parametros(sessao, visitante.id, demonstracao)
        return
    if anterior is None or atuais is None:
        return
    antes = carga_repo.obter_ultima_carga(sessao, anterior)
    veio_da_demonstracao = (carga_repo.tem_marca(antes, carga_repo.DEMONSTRACAO)
                            or carga_repo.tem_marca(antes, carga_repo.PARAMETROS_DE_EXEMPLO))
    if veio_da_demonstracao and atuais.model_dump() == exemplo.PARAMETROS.model_dump():
        carga_repo.marcar(sessao, conjunto_id, carga_repo.PARAMETROS_DE_EXEMPLO)


def _conferir_vaga(sessao: Session, visitante: Visitante) -> None:
    """Quem já tem dados só troca os seus: não ocupa outra vaga."""
    if visitante.conjunto_id is None and espaco_repo.contar_com_dados(
            sessao, visitante.id) >= visitante.cfg.limite_espacos_com_dados:
        raise LimiteDeEspacos()


def _enviar(sessao: Session, visitante: Visitante, conteudos: dict[str, bytes], dono: str | None,
            demonstracao: Parametros | None) -> ResultadoCarga:
    try:
        _conferir_vaga(sessao, visitante)  # sem vaga, nem processa os arquivos
        processado = carga_dados.processar_detalhado(conteudos)
        if processado["erros"]:
            return carga_dados.recusada(processado)
        _conferir_vaga(sessao, visitante)  # de novo: pode ter lotado enquanto processava; antes de gravar milhares de linhas
        if visitante.id is None:
            visitante.materializar(sessao)
        conjunto = espaco_repo.criar_conjunto(sessao, espacos.agora())
        resultado = carga_dados.gravar(sessao, conjunto.id, processado)

        if dono and not espaco_repo.renovar_trava(sessao, visitante.id, "envio", dono,
                                                  espacos.VALIDADE_DAS_TRAVAS["envio"]):
            raise EnvioEmAndamento()
        anterior = espaco_repo.conjunto_em_uso(sessao, visitante.id, para_mudar=True).conjunto_id
        if anterior is not None and demonstracao is not None:  # outro pedido carregou primeiro
            raise DadosJaCarregados()
        if anterior is None:
            # A contagem das vagas vale de verdade aqui, com todos os envios em fila até o commit.
            travar_transacao(sessao, TRAVA_VAGAS)
            visitante.conjunto_id = None
            _conferir_vaga(sessao, visitante)
        espaco_repo.usar_conjunto(sessao, visitante.id, conjunto.id, espacos.agora())
        _marcar_carga(sessao, visitante, conjunto.id, anterior, demonstracao)
        if anterior is not None:
            espacos.apagar_conjunto(sessao, anterior)
        # lido antes do commit: depois dele, outro pedido já pode trocar ou apagar este conjunto
        carga = carga_repo.obter_ultima_carga(sessao, conjunto.id)
        resultado.registro = {"carregada_em": carga.carregada_em, "arquivos": carga.arquivos, "ajustes": carga.ajustes}
        sessao.commit()
    except Exception:
        sessao.rollback()
        raise
    visitante.conjunto_id = conjunto.id
    visitante.confirmar()
    return resultado
