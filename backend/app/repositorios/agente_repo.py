"""Rodadas e rascunhos do agente, por espaço. Não faz commit."""
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.modelos import ItemRascunhoModelo, RascunhoPedidoModelo, RodadaAgenteModelo


def ids_aprovados(sessao: Session, espaco_id: int, assinatura: str,
                  menos_rascunho: int | None = None) -> set[str]:
    comando = (select(ItemRascunhoModelo.sugestao_id)
               .join(RascunhoPedidoModelo, RascunhoPedidoModelo.id == ItemRascunhoModelo.rascunho_id)
               .join(RodadaAgenteModelo, RodadaAgenteModelo.id == RascunhoPedidoModelo.rodada_id)
               .where(RascunhoPedidoModelo.espaco_id == espaco_id, RascunhoPedidoModelo.status == "aprovado",
                      RodadaAgenteModelo.assinatura == assinatura))
    if menos_rascunho is not None:
        comando = comando.where(RascunhoPedidoModelo.id != menos_rascunho)
    return set(sessao.scalars(comando))


def contar_aprovados(sessao: Session, espaco_id: int, fora_da_assinatura: str | None = None) -> int:
    comando = (select(func.count()).select_from(RascunhoPedidoModelo)
               .join(RodadaAgenteModelo, RodadaAgenteModelo.id == RascunhoPedidoModelo.rodada_id)
               .where(RascunhoPedidoModelo.espaco_id == espaco_id, RascunhoPedidoModelo.status == "aprovado"))
    if fora_da_assinatura is not None:
        comando = comando.where(RodadaAgenteModelo.assinatura != fora_da_assinatura)
    return sessao.scalar(comando)


def substituir_pendentes(sessao: Session, espaco_id: int, com_as_sugestoes: list[str] | None = None) -> None:
    """Sem a lista, todos os pendentes; com ela, só os que têm alguma dessas sugestões."""
    consulta = update(RascunhoPedidoModelo).where(RascunhoPedidoModelo.espaco_id == espaco_id,
                                                  RascunhoPedidoModelo.status == "pendente")
    if com_as_sugestoes is not None:
        consulta = consulta.where(RascunhoPedidoModelo.id.in_(
            select(ItemRascunhoModelo.rascunho_id).where(ItemRascunhoModelo.espaco_id == espaco_id,
                                                         ItemRascunhoModelo.sugestao_id.in_(com_as_sugestoes))))
    sessao.execute(consulta.values(status="substituido"))


def ultima_rodada(sessao: Session, espaco_id: int) -> RodadaAgenteModelo | None:
    return sessao.scalars(select(RodadaAgenteModelo).where(RodadaAgenteModelo.espaco_id == espaco_id)
                          .order_by(RodadaAgenteModelo.id.desc()).limit(1)).first()


def rodada(sessao: Session, espaco_id: int, rodada_id: int) -> RodadaAgenteModelo | None:
    return sessao.scalars(select(RodadaAgenteModelo).where(RodadaAgenteModelo.espaco_id == espaco_id,
                                                           RodadaAgenteModelo.id == rodada_id)).first()


def rascunho(sessao: Session, espaco_id: int, rascunho_id: int) -> RascunhoPedidoModelo | None:
    """None também quando o rascunho é de outro espaço."""
    return sessao.scalars(select(RascunhoPedidoModelo).where(RascunhoPedidoModelo.espaco_id == espaco_id,
                                                             RascunhoPedidoModelo.id == rascunho_id)).first()


def rascunhos_da_rodada(sessao: Session, espaco_id: int, rodada_id: int) -> list[RascunhoPedidoModelo]:
    return list(sessao.scalars(select(RascunhoPedidoModelo).where(
        RascunhoPedidoModelo.espaco_id == espaco_id, RascunhoPedidoModelo.rodada_id == rodada_id)
        .order_by(RascunhoPedidoModelo.id)))


def pendentes_de_outras_rodadas(sessao: Session, espaco_id: int, rodada_id: int) -> list[RascunhoPedidoModelo]:
    return list(sessao.scalars(select(RascunhoPedidoModelo).where(
        RascunhoPedidoModelo.espaco_id == espaco_id, RascunhoPedidoModelo.rodada_id != rodada_id,
        RascunhoPedidoModelo.status == "pendente").order_by(RascunhoPedidoModelo.id)))


def aprovados_de_outras_rodadas(sessao: Session, espaco_id: int, rodada_id: int) -> list[RascunhoPedidoModelo]:
    """Os aprovados mais recentes primeiro."""
    return list(sessao.scalars(select(RascunhoPedidoModelo).where(
        RascunhoPedidoModelo.espaco_id == espaco_id, RascunhoPedidoModelo.rodada_id != rodada_id,
        RascunhoPedidoModelo.status == "aprovado")
        .order_by(RascunhoPedidoModelo.decidido_em.desc(), RascunhoPedidoModelo.id.desc())))


def itens(sessao: Session, espaco_id: int, rascunho_id: int) -> list[dict]:
    linhas = sessao.scalars(select(ItemRascunhoModelo).where(ItemRascunhoModelo.espaco_id == espaco_id,
                                                             ItemRascunhoModelo.rascunho_id == rascunho_id))
    return sorted((i.dados for i in linhas), key=lambda d: (d["sku"], d["ordem"]))
