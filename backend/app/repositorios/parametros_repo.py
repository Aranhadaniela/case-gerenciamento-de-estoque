"""Parâmetros (uma linha) e campanhas de um espaço. Não faz commit."""
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.esquemas.parametros import Campanha, NiveisServico, Parametros
from app.modelos import CampanhaModelo, ParametrosModelo


def salvar_parametros(sessao: Session, espaco_id: int, p: Parametros) -> None:
    """Substitui os parâmetros e TODAS as campanhas."""
    sessao.merge(ParametrosModelo(
        espaco_id=espaco_id,
        orcamento_90_dias=p.orcamento_90_dias,
        custo_capital_ano=p.custo_capital_ano,
        custo_armazenagem_mes=p.custo_armazenagem_mes,
        desconto_maximo=p.desconto_maximo,
        nivel_servico_a=p.nivel_servico.A,
        nivel_servico_b=p.nivel_servico.B,
        nivel_servico_c=p.nivel_servico.C,
        limite_cobertura_dias=p.limite_cobertura_dias,
        periodo_revisao_dias=p.periodo_revisao_dias,
    ))
    sessao.execute(delete(CampanhaModelo).where(CampanhaModelo.espaco_id == espaco_id))
    sessao.add_all(CampanhaModelo(espaco_id=espaco_id, nome=c.nome, inicio=c.inicio, fim=c.fim) for c in p.campanhas)


def obter_parametros(sessao: Session, espaco_id: int) -> Parametros | None:
    linha = sessao.get(ParametrosModelo, espaco_id, populate_existing=True)
    if linha is None:
        return None
    campanhas = sessao.scalars(select(CampanhaModelo).where(CampanhaModelo.espaco_id == espaco_id).order_by(CampanhaModelo.inicio, CampanhaModelo.id))
    return Parametros(
        orcamento_90_dias=linha.orcamento_90_dias,
        custo_capital_ano=linha.custo_capital_ano,
        custo_armazenagem_mes=linha.custo_armazenagem_mes,
        desconto_maximo=linha.desconto_maximo,
        nivel_servico=NiveisServico(A=linha.nivel_servico_a, B=linha.nivel_servico_b,
                                    C=linha.nivel_servico_c),
        limite_cobertura_dias=linha.limite_cobertura_dias,
        periodo_revisao_dias=linha.periodo_revisao_dias,
        campanhas=[Campanha(nome=c.nome, inicio=c.inicio, fim=c.fim) for c in campanhas],
    )
