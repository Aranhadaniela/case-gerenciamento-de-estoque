"""Espaço de cada visitante: quem é, quando nasce, quando vence e como é apagado.

Sem cookie não há espaço nem dados, e nada é gravado. O espaço nasce na primeira mudança (parâmetros ou
envio de CSVs), na mesma transação dela."""
import hashlib
import logging
import secrets
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agente.erros import RodadaEmAndamento
from app.config import Configuracoes
from app.repositorios import dados_repo, espaco_repo
from app.servicos.entradas import NENHUM, Escopo
from app.servicos.excecoes import EnvioEmAndamento, EspacoApagado

log = logging.getLogger("estoque.espacos")

# O último uso é gravado no máximo a cada tanto, para não escrever a cada leitura.
INTERVALO_DO_ULTIMO_USO = timedelta(minutes=5)
# Só vence se o processo cair ou travar.
VALIDADE_DAS_TRAVAS = {"agente": timedelta(minutes=5), "envio": timedelta(minutes=10)}


def agora() -> datetime:
    return datetime.now(timezone.utc)


def assinar_codigo(codigo: str) -> str:
    """O que vai para o banco: nunca o código puro."""
    return hashlib.sha256(codigo.encode()).hexdigest()


class Visitante:
    """Quem fez o pedido. `id` é None enquanto não há espaço; `conjunto_id`, enquanto não há dados."""

    def __init__(self, cfg: Configuracoes, codigo: str | None):
        self.cfg = cfg
        self._codigo = codigo
        self.cookie: str | None = None  # código a gravar na resposta
        self.apagar_cookie = False
        self.id = self.conjunto_id = self.ultimo_uso = None
        self.expirado = False
        self._novo: str | None = None

    @property
    def escopo(self) -> Escopo:
        """De onde ler. O que falta vira NENHUM, que não existe no banco: a leitura volta vazia."""
        return Escopo(self.conjunto_id or NENHUM, self.id or NENHUM)

    @property
    def expira_em(self) -> datetime | None:
        return None if self.id is None else self.ultimo_uso + timedelta(hours=self.cfg.espaco_horas)

    def localizar(self, sessao: Session) -> None:
        """Lê do banco o que o cookie indica. Cookie inválido ou vencido vale como nenhum."""
        linha = None
        if self._codigo:
            limite = agora() - timedelta(hours=self.cfg.espaco_horas)
            linha = espaco_repo.buscar_por_codigo(sessao, assinar_codigo(self._codigo), limite)
        self.id, self.conjunto_id, self.ultimo_uso = linha or (None, None, None)
        self.expirado = bool(self._codigo) and linha is None

    def registrar_uso(self, sessao: Session) -> None:
        """Transação curta, só dela. Se falhar, a consulta segue."""
        if self.id is None or agora() - self.ultimo_uso < INTERVALO_DO_ULTIMO_USO:
            return
        try:
            quando = agora()
            espaco_repo.marcar_uso(sessao, self.id, quando)
            sessao.commit()
        except Exception:
            sessao.rollback()
            log.exception("Não foi possível registrar o último uso de um espaço")
            return
        self.ultimo_uso, self.cookie = quando, self._codigo  # renova também o cookie

    def materializar(self, sessao: Session, para_mudar: bool = False) -> Escopo:
        """O escopo em que se pode GRAVAR, criando o espaço se preciso. Não faz commit: depois dele,
        chame `confirmar()` para o cookie ser enviado. Segura o conjunto em uso até o fim da transação.
        Com `para_mudar`, espera quem está segurando: é o que muda o que as rodadas leem. No banco, o
        padrão é FOR SHARE e `para_mudar` é FOR NO KEY UPDATE, que conflitam entre si."""
        linha = None if self.id is None else espaco_repo.conjunto_em_uso(sessao, self.id, para_mudar)
        if linha is None:  # sem espaço (ou apagado agora há pouco)
            codigo = secrets.token_urlsafe(32)
            quando = agora()
            self.id = espaco_repo.criar_espaco(sessao, assinar_codigo(codigo), None, quando)
            self.conjunto_id = None
            self._codigo, self.ultimo_uso, self._novo = codigo, quando, codigo
        else:
            self.conjunto_id = linha.conjunto_id
        return self.escopo

    def confirmar(self) -> None:
        """Depois do commit: manda o cookie do espaço recém-criado, mesmo que o pedido ainda falhe."""
        if self._novo:
            self.cookie, self._novo = self._novo, None

    def codigo_hash(self) -> str | None:
        return assinar_codigo(self._codigo) if self._codigo else None

    def esquecer(self) -> None:
        """A resposta apaga o cookie."""
        self._codigo = self.cookie = self._novo = None
        self.id = self.conjunto_id = self.ultimo_uso = None
        self.apagar_cookie = True


def limpar_vencidos(sessao: Session, cfg: Configuracoes) -> None:
    """Sem agendador: roda quando um espaço vai ser criado ou chega um envio. Transação própria."""
    try:
        espaco_repo.apagar_vencidos(sessao, agora() - timedelta(hours=cfg.espaco_horas))
        for conjunto_id in espaco_repo.conjuntos_sem_espaco(sessao):
            apagar_conjunto(sessao, conjunto_id)
        espaco_repo.apagar_usos_antigos(sessao, agora() - timedelta(hours=24))
        sessao.commit()
    except Exception:
        sessao.rollback()
        raise


def apagar_conjunto(sessao: Session, conjunto_id: int) -> None:
    dados_repo.apagar_dados(sessao, conjunto_id)
    espaco_repo.apagar_conjunto(sessao, conjunto_id)


@contextmanager
def trava(sessao: Session, espaco_id: int, tipo: str, ocupada: type[Exception]):
    """Marca "em andamento" confirmada no banco antes do bloco e solta no fim. Dentro dele, o que não
    foi confirmado é descartado."""
    dono = uuid.uuid4().hex
    try:
        tomada = espaco_repo.tomar_trava(sessao, espaco_id, tipo, dono, VALIDADE_DAS_TRAVAS[tipo])
    except IntegrityError:  # a chave estrangeira falhou: o espaço foi apagado agora há pouco
        sessao.rollback()
        raise EspacoApagado() from None
    if not tomada:
        sessao.rollback()
        raise ocupada()
    sessao.commit()
    try:
        yield dono
    finally:
        sessao.rollback()
        espaco_repo.soltar_trava(sessao, espaco_id, tipo, dono)
        sessao.commit()


def apagar_espaco(sessao: Session, visitante: Visitante) -> None:
    """Apaga tudo o que é do visitante, mesmo de um espaço já vencido que a limpeza ainda não levou.
    Sem espaço, só apaga o cookie."""
    codigo_hash = visitante.codigo_hash()
    linha = espaco_repo.buscar_por_codigo(sessao, codigo_hash) if codigo_hash else None
    if linha is not None:
        try:
            with trava(sessao, linha.id, "envio", EnvioEmAndamento), \
                    trava(sessao, linha.id, "agente", RodadaEmAndamento):
                em_uso = espaco_repo.conjunto_em_uso(sessao, linha.id, para_mudar=True)
                espaco_repo.apagar_espaco(sessao, linha.id)
                if em_uso is not None and em_uso.conjunto_id is not None:
                    apagar_conjunto(sessao, em_uso.conjunto_id)
                sessao.commit()
        except EspacoApagado:
            pass  # outro pedido apagou primeiro: é o resultado que se queria
    visitante.esquecer()
