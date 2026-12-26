"""Rodadas do agente e decisão sobre os rascunhos.

Nenhuma transação fica aberta enquanto se espera o modelo. Uma rodada por vez, marcada no banco
(app/repositorios/agente_repo.py). Tudo é gravado no fim, em uma transação, depois de conferir de
novo a assinatura dos dados."""
import time
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.agente import erros
from app.agente.cliente import ClienteIA
from app.agente.contexto import Contexto
from app.agente.execucao import executar
from app.agente.mensagem import montar_mensagem
from app.banco import TRAVA_USO_IA, travar_transacao
from app.config import Configuracoes
from app.fila import calculando
from app.modelos import ItemRascunhoModelo, RascunhoPedidoModelo, RodadaAgenteModelo
from app.repositorios import acoes_repo, agente_repo, espaco_repo
from app.servicos import espacos
from app.servicos.aprovadas import assinar
from app.servicos.entradas import Escopo, carregar_entradas
from app.servicos.espacos import Visitante
from app.servicos.excecoes import DadosNaoCarregados, ParametrosAusentes


# ------------------------------------------------------------------ travas


# ------------------------------------------------------------------ rodada

def _conferir_envio_a_ia(cfg: Configuracoes, confirmado: bool) -> None:
    """Nada vai para o modelo sem quem publica ter liberado e a pessoa ter confirmado, nesta ordem."""
    if not cfg.ia_permitir_dados_proprios:
        raise erros.DadosPropriosBloqueados()
    if not confirmado:
        raise erros.ConfirmacaoNecessaria()


def _conferir_limites(sessao: Session, espaco_id: int, cfg: Configuracoes) -> None:
    desde = espacos.agora() - timedelta(hours=24)
    if espaco_repo.contar_usos(sessao, desde, espaco_id) >= cfg.ia_rodadas_por_espaco_dia:
        raise erros.LimiteDoEspaco()
    if espaco_repo.contar_usos(sessao, desde, None) >= cfg.ia_rodadas_por_dia:
        raise erros.LimiteTotal()


def rodar(sessao: Session, visitante: Visitante, cliente: ClienteIA, confirmado: bool) -> dict:
    """Tudo o que pode recusar o pedido é conferido antes de qualquer chamada. Sem dados, para aqui:
    por isso, daqui em diante o espaço existe."""
    with calculando():
        carregar_entradas(sessao, visitante.escopo)
    _conferir_envio_a_ia(visitante.cfg, confirmado)
    cliente.verificar()
    _conferir_limites(sessao, visitante.id, visitante.cfg)
    with espacos.trava(sessao, visitante.id, "agente", erros.RodadaEmAndamento) as dono:
        _rodar_com_a_marca(sessao, visitante, cliente, dono)
        # lida ainda com a marca: solta antes, outra rodada poderia entrar e ser devolvida aqui
        return ultima(sessao, visitante.escopo.espaco_id)


def _rodar_com_a_marca(sessao: Session, visitante: Visitante, cliente: ClienteIA, dono: str) -> None:
    with calculando():  # a vez vem antes da trava que materializar() toma no banco
        escopo = visitante.materializar(sessao)  # o conjunto em uso, lido agora
        tabelas, parametros = carregar_entradas(sessao, escopo)
        assinatura = assinar(tabelas, parametros)
        contexto = Contexto(tabelas, parametros, acoes_repo.listar_acoes(sessao, escopo.espaco_id),
                            agente_repo.ids_aprovados(sessao, escopo.espaco_id, assinatura))
        sessao.commit()  # daqui até a gravação não há transação aberta
    contada = False

    def antes_de_chamar():
        nonlocal contada
        _renovar(sessao, escopo.espaco_id, dono)
        sessao.commit()
        if not contada:  # conta a rodada uma vez, só se ela for mesmo chamar o modelo
            travar_transacao(sessao, TRAVA_USO_IA)
            _conferir_limites(sessao, escopo.espaco_id, visitante.cfg)
            espaco_repo.registrar_uso(sessao, escopo.espaco_id, espacos.agora())
            sessao.commit()
            contada = True

    iniciada_em, relogio = datetime.now().replace(microsecond=0), time.monotonic()
    resultado = executar(contexto, cliente, antes_de_chamar=antes_de_chamar)
    duracao = round(time.monotonic() - relogio, 2)
    with calculando():
        _gravar(sessao, visitante, dono, assinatura, contexto, resultado, cliente.modelo, iniciada_em, duracao)


def _renovar(sessao: Session, espaco_id: int, dono: str) -> None:
    if not espaco_repo.renovar_trava(sessao, espaco_id, "agente", dono, espacos.VALIDADE_DAS_TRAVAS["agente"]):
        raise erros.RodadaEmAndamento("Esta rodada demorou demais e outra começou. Nada foi gravado.")


def _gravar(sessao: Session, visitante: Visitante, dono: str, assinatura: str, contexto: Contexto,
            resultado: dict, modelo: str, iniciada_em: datetime, duracao: float) -> None:
    espaco_id = visitante.id
    _renovar(sessao, espaco_id, dono)
    try:
        atual = assinar(*carregar_entradas(sessao, visitante.materializar(sessao)))
    except (DadosNaoCarregados, ParametrosAusentes):
        atual = None
    if atual != assinatura:
        raise erros.DadosMudaramNaRodada()
    rodada = RodadaAgenteModelo(
        espaco_id=espaco_id, iniciada_em=iniciada_em, duracao_segundos=duracao, modelo=modelo, assinatura=assinatura,
        data_referencia=contexto.data_ref.date(), ja_aprovadas=sorted(contexto.ja_aprovadas),
        **{k: resultado[k] for k in ("status", "chamadas", "resumo", "explicacao", "passos", "seguradas",
                                     "recomendacao")})
    sessao.add(rodada)
    sessao.flush()
    if resultado["status"] == "concluida" or resultado["rascunhos"]:
        # Rodada que não terminou só substitui os pendentes que repetem alguma compra dela.
        agente_repo.substituir_pendentes(
            sessao, espaco_id, None if resultado["status"] == "concluida" else
            [i["id"] for r in resultado["rascunhos"] for i in r["itens"]])
        nomes = dict(contexto.tabelas["fornecedores"][["fornecedor", "nome_fornecedor"]].itertuples(index=False))
        for r in resultado["rascunhos"]:
            rascunho = RascunhoPedidoModelo(
                espaco_id=espaco_id, rodada_id=rodada.id, fornecedor=r["fornecedor"], nome_fornecedor=nomes[r["fornecedor"]],
                status="pendente", justificativa=r["justificativa"], riscos=r["riscos"],
                pedido_ao_fornecedor=r["pedido_ao_fornecedor"], data_pedido=contexto.primeiro_dia.date())
            sessao.add(rascunho)
            sessao.flush()
            sessao.add_all(ItemRascunhoModelo(espaco_id=espaco_id, rascunho_id=rascunho.id, sugestao_id=i["id"], dados=i)
                           for i in r["itens"])
    sessao.commit()


# ------------------------------------------------------------------ leitura

def _rascunho(sessao: Session, r: RascunhoPedidoModelo) -> dict:
    itens = agente_repo.itens(sessao, r.espaco_id, r.id)
    return {c: getattr(r, c) for c in (
        "id", "rodada_id", "fornecedor", "nome_fornecedor", "status", "justificativa", "riscos",
        "pedido_ao_fornecedor", "data_pedido", "decidido_em")} | {
        "itens": itens, "valor_total": sum(i["valor"] for i in itens),
        "unidades_total": sum(i["quantidade_unidades"] for i in itens),
        "custo_antecipacao_total": sum(i["custo_antecipacao"] for i in itens)}


def ultima(sessao: Session, espaco_id: int) -> dict | None:
    rodada = agente_repo.ultima_rodada(sessao, espaco_id)
    if rodada is None:
        return None
    return {c: getattr(rodada, c) for c in (
        "id", "iniciada_em", "duracao_segundos", "modelo", "status", "chamadas", "data_referencia", "resumo",
        "explicacao", "passos", "seguradas", "recomendacao", "ja_aprovadas")} | {
        "resumo_do_app": next((p["frases_do_app"] for p in rodada.passos if p.get("frases_do_app")), []),
        "rascunhos": [_rascunho(sessao, r)
                      for r in agente_repo.rascunhos_da_rodada(sessao, espaco_id, rodada.id)],
        "pendentes_anteriores": [_rascunho(sessao, r) for r in
                                 agente_repo.pendentes_de_outras_rodadas(sessao, espaco_id, rodada.id)],
        "aprovados_anteriores": [_rascunho(sessao, r) for r in
                                 agente_repo.aprovados_de_outras_rodadas(sessao, espaco_id, rodada.id)]}


# ------------------------------------------------------------------ decisão e mensagem

def _buscar(sessao: Session, espaco_id: int, rascunho_id: int) -> tuple[RascunhoPedidoModelo, str]:
    """O rascunho (só se for deste espaço) e a assinatura da rodada dele."""
    rascunho = agente_repo.rascunho(sessao, espaco_id, rascunho_id)
    if rascunho is None:
        raise erros.RascunhoNaoEncontrado()
    return rascunho, agente_repo.rodada(sessao, espaco_id, rascunho.rodada_id).assinatura


def decidir(sessao: Session, visitante: Visitante, rascunho_id: int, status: str) -> dict:
    """pendente -> aprovado | descartado; aprovado -> descartado (desfazer). Usa a mesma marca das
    rodadas: não dá para decidir no meio de uma rodada."""
    if visitante.id is None:  # quem não tem espaço não tem rascunho
        raise erros.RascunhoNaoEncontrado()
    with espacos.trava(sessao, visitante.id, "agente", erros.RodadaEmAndamento):
        escopo: Escopo = visitante.materializar(sessao)
        rascunho, assinatura = _buscar(sessao, escopo.espaco_id, rascunho_id)
        if assinar(*carregar_entradas(sessao, escopo)) != assinatura:
            raise erros.RascunhoDesatualizado()
        if status != rascunho.status:
            if rascunho.status in ("descartado", "substituido"):
                raise erros.RascunhoIndisponivel()
            _conferir_decisao(sessao, rascunho, assinatura, status)
            rascunho.status, rascunho.decidido_em = status, datetime.now().replace(microsecond=0)
        saida = _rascunho(sessao, rascunho)
        sessao.commit()
    return saida


def _conferir_decisao(sessao: Session, rascunho: RascunhoPedidoModelo, assinatura: str, status: str) -> None:
    itens = agente_repo.itens(sessao, rascunho.espaco_id, rascunho.id)
    aqui = {i["id"] for i in itens}
    aprovados = agente_repo.ids_aprovados(sessao, rascunho.espaco_id, assinatura, menos_rascunho=rascunho.id)
    if status == "aprovado":
        if aqui & aprovados:
            raise erros.RascunhoIndisponivel("Há itens que já estão em um rascunho aprovado.")
        if any(i["ordem"] > 1 and f"{i['sku']}#{i['ordem'] - 1}" not in aqui | aprovados for i in itens):
            raise erros.CompraAnteriorPendente()
    elif rascunho.status == "aprovado":
        if any(f"{i['sku']}#{i['ordem'] + 1}" in aprovados for i in itens):
            raise erros.CompraPosteriorAprovada()


def mensagem(sessao: Session, escopo: Escopo, rascunho_id: int) -> dict:
    """Só para rascunho pendente (e em dia) ou aprovado."""
    r, assinatura = _buscar(sessao, escopo.espaco_id, rascunho_id)
    if r.status in ("descartado", "substituido"):
        raise erros.RascunhoIndisponivel()
    if r.status == "pendente" and assinar(*carregar_entradas(sessao, escopo)) != assinatura:
        raise erros.RascunhoDesatualizado()
    return {"texto": montar_mensagem(r.fornecedor, r.nome_fornecedor, f"{r.data_pedido:%Y-%m-%d}",
                                     r.pedido_ao_fornecedor, agente_repo.itens(sessao, escopo.espaco_id, r.id))}
