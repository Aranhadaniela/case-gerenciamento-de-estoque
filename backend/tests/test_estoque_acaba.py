"""Data em que o estoque acaba (só informação) e grupo da sugestão."""
import numpy as np
import pandas as pd

from app.calculo.compras import classificar_grupo, dia_em_que_o_estoque_acaba, simular_sku


def _chegadas(tamanho, **dias):
    c = np.zeros(tamanho + 1)
    for d, q in dias.items():
        c[int(d.lstrip("d"))] += q
    return c


def test_uma_falta_so():
    previsao = np.full(40, 10.0)  # estoque 50 acaba no fim do dia 4
    acaba, depois = dia_em_que_o_estoque_acaba(50, previsao, _chegadas(40), chegada=8, dias_decisao=30)
    assert (acaba, depois) == (4, True)


def test_estoque_que_nao_acaba():
    previsao = np.full(40, 10.0)
    assert dia_em_que_o_estoque_acaba(10_000, previsao, _chegadas(40), chegada=8, dias_decisao=30) == (None, False)


def test_pedido_em_aberto_resolve_a_falta_antes():
    previsao = np.full(40, 10.0)
    # estoque 50 acabaria no dia 4, mas um pedido em aberto de 500 chega no dia 3
    chegadas = _chegadas(40, d3=500)
    acaba, depois = dia_em_que_o_estoque_acaba(50, previsao, chegadas, chegada=8, dias_decisao=30)
    assert (acaba, depois) == (None, False)  # 500 un duram além do horizonte de 30 dias


def test_falta_antiga_resolvida_nao_marca_a_seguinte_como_atrasada():
    previsao = np.full(60, 10.0)
    # faltou nos dias 4..5; a chegada do dia 6 (200 un) repõe; a seguinte chega no dia 20 com saldo positivo
    chegadas = _chegadas(60, d6=200)
    acaba, depois = dia_em_que_o_estoque_acaba(50, previsao, chegadas, chegada=20, dias_decisao=40)
    assert depois is False  # saldo do dia 19 > 0: a falta antiga não conta
    assert acaba == 25      # 190 un sobram no dia 6 e zeram no fim do dia 25


def test_falta_depois_da_chegada_ou_sequencia_sem_estoque():
    previsao = np.full(60, 10.0)
    chegadas = _chegadas(60)
    # estoque zerado desde o início
    assert dia_em_que_o_estoque_acaba(0, previsao, chegadas, chegada=5, dias_decisao=30) == (0, True)


def test_chegada_depois_do_horizonte_projeta_ate_a_chegada():
    previsao = np.full(80, 10.0)
    acaba, depois = dia_em_que_o_estoque_acaba(50, previsao, _chegadas(80), chegada=40, dias_decisao=30)
    assert (acaba, depois) == (4, True)


def test_duas_sugestoes_do_mesmo_sku_so_a_primeira_chega_atrasada():
    previsao = np.full(200, 10.0)
    sug, _ = simular_sku(estoque_inicial=50, previsao=previsao, lead=10, estoque_seguranca=0.0,
                         revisao=5, lote=1, abertos=[], dias_decisao=90)
    assert len(sug) >= 2
    assert sug[0]["chega_depois"] is True
    assert sug[1]["chega_depois"] is False  # a primeira chegada já repôs o estoque


def test_informacao_nao_muda_quantidades():
    previsao = np.full(200, 10.0)
    sug, _ = simular_sku(50, previsao, 10, 0.0, 5, 1, [], 90)
    # demanda de 15 dias (10 de lead time + 5 de revisão) = 150; posição 50; falta 100
    assert sug[0]["t"] == 0 and sug[0]["quantidade"] == 100


def test_grupo_da_sugestao():
    d1 = pd.Timestamp("2026-07-01")
    assert classificar_grupo("dentro_do_orcamento", d1, d1) == "agora"
    assert classificar_grupo("dentro_do_orcamento", d1 + pd.Timedelta(days=3), d1) == "proximas"
    assert classificar_grupo("fora_do_orcamento", d1, d1) == "fora_do_orcamento"
