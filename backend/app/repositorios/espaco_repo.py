"""Espaços, conjuntos de dados, marcas de "em andamento" e uso do agente. Não faz commit."""
from datetime import datetime, timedelta

from sqlalchemy import delete, exists, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as insert_pg
from sqlalchemy.orm import Session

from app.modelos import ConjuntoDadosModelo, EspacoModelo, TravaModelo, UsoAgenteModelo


# ------------------------------------------------------------------ conjuntos

def criar_conjunto(sessao: Session, agora: datetime) -> ConjuntoDadosModelo:
    conjunto = ConjuntoDadosModelo(criado_em=agora)
    sessao.add(conjunto)
    sessao.flush()
    return conjunto


def apagar_conjunto(sessao: Session, conjunto_id: int) -> None:
    """Só a linha do conjunto: as tabelas de dados são apagadas antes, em bloco (dados_repo)."""
    sessao.execute(delete(ConjuntoDadosModelo).where(ConjuntoDadosModelo.id == conjunto_id))


def conjuntos_sem_espaco(sessao: Session) -> list[int]:
    return list(sessao.scalars(select(ConjuntoDadosModelo.id).where(
        ~exists().where(EspacoModelo.conjunto_id == ConjuntoDadosModelo.id))))


# ------------------------------------------------------------------ espaços

def buscar_por_codigo(sessao: Session, codigo_hash: str, usado_depois_de: datetime | None = None):
    """(id, conjunto_id, ultimo_uso) do espaço, ou None. Com `usado_depois_de`, só se ainda válido."""
    comando = select(EspacoModelo.id, EspacoModelo.conjunto_id, EspacoModelo.ultimo_uso).where(
        EspacoModelo.codigo_hash == codigo_hash)
    if usado_depois_de is not None:
        comando = comando.where(EspacoModelo.ultimo_uso > usado_depois_de)
    return sessao.execute(comando).first()


def conjunto_em_uso(sessao: Session, espaco_id: int, para_mudar: bool = False):
    """Linha (conjunto_id,) lida agora, segurando o espaço até o fim da transação, para o conjunto
    não ser trocado enquanto ela grava. None se o espaço não existe mais."""
    return sessao.execute(select(EspacoModelo.conjunto_id).where(EspacoModelo.id == espaco_id)
                          .with_for_update(read=not para_mudar, key_share=para_mudar)).first()


def criar_espaco(sessao: Session, codigo_hash: str, conjunto_id: int | None, agora: datetime) -> int:
    return sessao.execute(insert(EspacoModelo).values(
        codigo_hash=codigo_hash, conjunto_id=conjunto_id, criado_em=agora, ultimo_uso=agora
    ).returning(EspacoModelo.id)).scalar_one()


def usar_conjunto(sessao: Session, espaco_id: int, conjunto_id: int, agora: datetime) -> None:
    sessao.execute(update(EspacoModelo).where(EspacoModelo.id == espaco_id)
                   .values(conjunto_id=conjunto_id, ultimo_uso=agora))


def apagar_espaco(sessao: Session, espaco_id: int) -> None:
    """O que é do espaço vai junto, pela exclusão em cascata. O conjunto de dados é apagado à parte."""
    sessao.execute(delete(EspacoModelo).where(EspacoModelo.id == espaco_id))


def marcar_uso(sessao: Session, espaco_id: int, agora: datetime) -> None:
    sessao.execute(update(EspacoModelo).where(EspacoModelo.id == espaco_id).values(ultimo_uso=agora))


def apagar_vencidos(sessao: Session, usado_antes_de: datetime) -> None:
    """Não toca em quem tem rodada ou envio em andamento. O resto do que é do espaço vai junto, pela
    exclusão em cascata."""
    em_andamento = exists().where(TravaModelo.espaco_id == EspacoModelo.id, TravaModelo.vence_em > func.now())
    ids = list(sessao.scalars(select(EspacoModelo.id).where(
        EspacoModelo.ultimo_uso <= usado_antes_de, ~em_andamento
    ).with_for_update(skip_locked=True)))
    if ids:
        sessao.execute(delete(EspacoModelo).where(EspacoModelo.id.in_(ids)))


def contar_com_dados(sessao: Session, menos_espaco: int | None) -> int:
    comando = select(func.count()).select_from(EspacoModelo).where(EspacoModelo.conjunto_id.is_not(None))
    if menos_espaco is not None:
        comando = comando.where(EspacoModelo.id != menos_espaco)
    return sessao.scalar(comando)


# ------------------------------------------------------------------ marcas de "em andamento"

def tomar_trava(sessao: Session, espaco_id: int, tipo: str, dono: str, validade: timedelta) -> bool:
    """Atômico entre processos: entra se não há marca ou se ela venceu (relógio do banco)."""
    comando = insert_pg(TravaModelo).values(espaco_id=espaco_id, tipo=tipo, dono=dono, vence_em=func.now() + validade)
    comando = comando.on_conflict_do_update(
        index_elements=[TravaModelo.espaco_id, TravaModelo.tipo], where=TravaModelo.vence_em < func.now(),
        set_={"dono": comando.excluded.dono, "vence_em": comando.excluded.vence_em},
    ).returning(TravaModelo.dono)
    return sessao.execute(comando).scalar_one_or_none() == dono


def renovar_trava(sessao: Session, espaco_id: int, tipo: str, dono: str, validade: timedelta) -> bool:
    """Também bloqueia a linha até o fim da transação. False se a marca passou para outro."""
    comando = (update(TravaModelo)
               .where(TravaModelo.espaco_id == espaco_id, TravaModelo.tipo == tipo, TravaModelo.dono == dono)
               .values(vence_em=func.now() + validade).returning(TravaModelo.espaco_id))
    return sessao.execute(comando).first() is not None


def soltar_trava(sessao: Session, espaco_id: int, tipo: str, dono: str) -> None:
    sessao.execute(delete(TravaModelo).where(TravaModelo.espaco_id == espaco_id, TravaModelo.tipo == tipo,
                                             TravaModelo.dono == dono))


# ------------------------------------------------------------------ uso do agente

def contar_usos(sessao: Session, desde: datetime, espaco_id: int | None) -> int:
    """`espaco_id=None` conta todos os espaços."""
    comando = select(func.count()).select_from(UsoAgenteModelo).where(UsoAgenteModelo.quando > desde)
    if espaco_id is not None:
        comando = comando.where(UsoAgenteModelo.espaco_id == espaco_id)
    return sessao.scalar(comando)


def registrar_uso(sessao: Session, espaco_id: int, agora: datetime) -> None:
    sessao.add(UsoAgenteModelo(espaco_id=espaco_id, quando=agora))


def apagar_usos_antigos(sessao: Session, antes_de: datetime) -> None:
    sessao.execute(delete(UsoAgenteModelo).where(UsoAgenteModelo.quando <= antes_de))
