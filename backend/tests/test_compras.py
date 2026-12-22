"""Simulação de compras com números redondos. Previsão 10 por dia, lead time 5, revisão 5."""
import numpy as np
import pandas as pd
import pytest

from app.calculo.compras import REFORCO, planejar_compras, simular_sku

H = 60


def prev(valor=10.0, **por_dia):
    p = np.full(H, float(valor))
    for dia, v in por_dia.items():
        p[int(dia[1:])] = v
    return p


def simular(estoque=100, previsao=None, lead=5, es=0.0, revisao=5, lote=1, abertos=(), dias=8, trilha=False):
    return simular_sku(estoque, prev() if previsao is None else previsao, lead, es, revisao, lote,
                       list(abertos), dias_decisao=dias, registrar_trilha=trilha)


def test_compra_no_dia_certo_com_conta_a_mao():
    # ponto de pedido = 10 * 5 = 50. Estoque da manhã: 100, 90, 80, 70, 60, 50 (dia 5) -> pede no dia 5.
    # quantidade = 10 * (5 + 5) - 50 = 50
    sugestoes, _ = simular()
    assert len(sugestoes) == 1
    s = sugestoes[0]
    assert (s["t"], s["chegada"], s["quantidade"], s["posicao"], s["ponto_pedido"]) == (5, 10, 50, 50, 50)


def test_um_dia_antes_ainda_nao_compra():
    sugestoes, trilha = simular(dias=5, trilha=True)  # decide só nos dias 0 a 4 (posições 100..60)
    assert sugestoes == [] and trilha[4]["posicao_manha"] == 60


def test_estoque_de_seguranca_antecipa_e_aumenta_a_compra():
    # ponto de pedido = 50 + 20 = 70: pede no dia 3 (posição 70). Quantidade = 100 + 20 - 70 = 50
    s = simular(es=20.0)[0][0]
    assert (s["t"], s["quantidade"]) == (3, 50)


def test_arredondamento_em_unidades_para_cima_ao_multiplo_do_lote():
    # falta 50, lote 20 -> 60
    assert simular(lote=20)[0][0]["quantidade"] == 60
    # falta exatamente múltiplo (50, lote 25) -> 50, sem sobrar
    assert simular(lote=25)[0][0]["quantidade"] == 50


def test_lote_minimo_vale_mesmo_quando_a_falta_e_pequena():
    # estoque 60: pede no dia 0 (posição 60 > 50? não) -> usa estoque 50: pede no dia 0, falta = 100 - 50 = 50
    # com falta pequena: previsão 1 por dia, lote 40 -> mínimo 40
    s = simular(estoque=5, previsao=prev(1.0), lote=40, dias=2)[0][0]
    assert s["quantidade"] == 40  # falta = 10 - 5 = 5, mas o lote mínimo é 40


def test_arredondamento_em_caixa_lote_e_moq_vezes_12():
    # moq 2 caixas = lote de 24 un. Falta 50 -> 3 lotes = 72 un = 6 caixas
    s = simular(lote=2 * 12)[0][0]
    assert s["quantidade"] == 72 and s["quantidade"] // 12 == 6


def test_pedido_em_aberto_evita_a_compra():
    sem_aberto = simular(dias=10)[0]
    com_aberto = simular(abertos=[(3, 100)], dias=10)[0]  # chegam 100 un no dia 3
    assert len(sem_aberto) >= 1 and com_aberto == []


def test_pedido_em_aberto_entra_na_posicao_e_na_quantidade():
    # sem o aberto, pediria no dia 5. Com 20 un chegando no dia 20, a posição sobe 20: pede no dia 7 (posição 30+20=50)
    s = simular(abertos=[(20, 20)], dias=10)[0][0]
    assert s["t"] == 7 and s["posicao"] == 50
    assert s["quantidade"] == 100 - 50  # previsão de 10 dias - posição


def test_campanha_antecipa_a_compra():
    # dias 5 a 9 com previsão 30 (x3). Sem campanha pediria no dia 5; com campanha o ponto de pedido
    # sobe e pede no dia 2: ponto = 10 + 10 + 30 + 30 + 30 ... confira: dias 2..6 = 10+10+10+30+30 = 90 e posição = 80
    p = prev(**{f"d{i}": 30.0 for i in range(5, 10)})
    s = simular(previsao=p)[0][0]
    assert s["t"] == 2 and s["posicao"] == 80 and s["ponto_pedido"] == 90


def test_estoque_projetado_nunca_fica_negativo():
    _, trilha = simular(estoque=15, dias=20, trilha=True)  # demanda 10/dia com estoque curto
    assert all(d["estoque_fim"] >= 0 for d in trilha)
    assert trilha[1]["estoque_fim"] == 0  # 15 - 10 = 5, depois 5 - 10 -> 0 (e não -5)


def test_sem_demanda_nao_compra_e_nao_divide_por_zero():
    sugestoes, _ = simular(estoque=0, previsao=prev(0.0), dias=10)
    assert sugestoes == []


def test_unidades_protegidas_com_conta_a_mao():
    # demanda dos dias 0..14 (até chegada 10 + revisão 5) = 150; menos estoque atual 100 = 50
    s = simular()[0][0]
    assert s["protegidas"] == 50
    # lote 20 -> quantidade 60, mas protegidas continuam 50 (o excesso é só reforço)
    assert simular(lote=20)[0][0]["protegidas"] == 50


def test_unidades_protegidas_descontam_pedidos_em_aberto_e_sugestoes_anteriores():
    # aberto de 20 chegando no dia 1 conta no intervalo; protegidas = 150 - 100 - 20 = 30 (quantidade 30)
    s = simular(abertos=[(1, 20)])[0][0]
    assert s["protegidas"] <= s["quantidade"]
    seg = simular(dias=20)[0]
    assert len(seg) >= 2
    # a 2ª sugestão desconta a 1ª: demanda(0, chegada2 + 5) - 100 - quantidade1
    assert seg[1]["protegidas"] == pytest.approx(min(10 * (seg[1]["chegada"] + 5) - 100 - seg[0]["quantidade"],
                                                     seg[1]["quantidade"]))


def test_unidades_protegidas_nunca_negativas_nem_acima_da_quantidade():
    # estoque alto e pedido em aberto grande: a conta bruta daria negativa -> 0 (reforço)
    sugestoes, _ = simular(estoque=100, es=400.0, dias=3)
    s = sugestoes[0]
    assert 0 <= s["protegidas"] <= s["quantidade"]


def test_alerta_chegada_depois_do_fim_do_estoque():
    # sem estoque de segurança o estoque acaba no dia 9 e a compra do dia 5 chega no 10
    assert simular()[0][0]["acaba"] == 9
    # com estoque de segurança suficiente não acaba antes da chegada
    assert simular(es=30.0)[0][0]["acaba"] is None


# --- planejar_compras: tabelas pequenas ---
REF = pd.Timestamp("2025-06-30")


def parametros(linhas):
    base = {"status": "ativo", "fornecedor": "F1", "classe": "A", "demanda_diaria": 10.0, "lead_time": 5.0,
            "estoque_seguranca": 0.0, "sem_dados_demanda": False, "pouco_historico": False}
    return pd.DataFrame([{**base, **l} for l in linhas])


def cadastro(linhas):
    base = {"custo_unitario": 4.0, "preco_venda": 10.0, "moq": 1, "unidade_compra": "un"}
    return pd.DataFrame([{**base, **l} for l in linhas])


def sem_abertos():
    return pd.DataFrame({"po_id": [], "sku": [], "quantidade": [], "data_pedido": []}).astype(
        {"po_id": str, "sku": str, "quantidade": int, "data_pedido": "datetime64[ns]"})


def planejar(par, cad, estoque, abertos=None, fatores=(), orcamento=1e9, **kw):
    return planejar_compras(parametros(par), cadastro(cad), pd.Series(estoque), sem_abertos() if abertos is None else abertos,
                            list(fatores), REF, orcamento=orcamento, revisao_dias=5, limite_cobertura_dias=120, **kw)


def test_descontinuado_nunca_recebe_sugestao():
    r = planejar([{"sku": "D", "status": "descontinuado"}], [{"sku": "D"}], {"D": 0})
    assert r["sugestoes"].empty and r["descontinuados_ignorados"] == 1 and r["nao_avaliados"].empty


def test_ativos_sem_dados_ficam_como_nao_avaliado_com_o_motivo():
    par = [{"sku": "A", "demanda_diaria": np.nan, "sem_dados_demanda": True, "estoque_seguranca": np.nan},
           {"sku": "B", "lead_time": np.nan, "estoque_seguranca": np.nan},
           {"sku": "C"}]
    r = planejar(par, [{"sku": s} for s in "ABC"], {"A": 5, "B": 5})  # C sem leitura de estoque
    assert dict(zip(r["nao_avaliados"]["sku"], r["nao_avaliados"]["motivo"])) == {
        "A": "sem demanda conhecida", "B": "sem lead time", "C": "sem leitura de estoque"}
    assert r["skus_avaliados"] == 0 and r["sugestoes"].empty


def test_sugestao_completa_com_valor_data_e_unidade_de_compra():
    # custo 4, preço 10: margem unitária 6. Estoque 100: pede no dia 5 (06/07 = D+6), chega no dia 10 (D+11)
    r = planejar([{"sku": "A"}], [{"sku": "A"}], {"A": 100})
    s = r["sugestoes"].iloc[0]
    assert s["data_pedido"] == pd.Timestamp("2025-07-06") and s["chegada_prevista"] == pd.Timestamp("2025-07-11")
    assert s["quantidade_unidades"] == 50 and s["valor"] == 200 and s["unidades_protegidas"] == 50
    assert s["margem_protegida"] == 300 and s["prioridade"] == 1.5  # 50 * 6 / 200
    assert s["situacao"] == "dentro_do_orcamento" and s["quantidade_unidade_compra"] == 50


def test_compra_em_caixa_mostra_caixas():
    r = planejar([{"sku": "A"}], [{"sku": "A", "unidade_compra": "cx 12 un", "moq": 2}], {"A": 100})
    s = r["sugestoes"].iloc[0]
    assert s["quantidade_unidades"] == 72 and s["quantidade_unidade_compra"] == 6 and s["valor"] == 72 * 4


def test_lead_time_fracionado_arredonda_para_cima():
    r = planejar([{"sku": "A", "lead_time": 4.2}], [{"sku": "A"}], {"A": 100})
    s = r["sugestoes"].iloc[0]
    assert (s["chegada_prevista"] - s["data_pedido"]).days == 5


def test_pedido_em_aberto_atrasado_chega_no_primeiro_dia_e_gera_alerta():
    # pedido de 20/06 com lead time 5 chegaria em 25/06 (antes da referência): atrasado, chega em D+1
    abertos = pd.DataFrame({"po_id": ["P1"], "sku": ["A"], "quantidade": [5000], "data_pedido": [pd.Timestamp("2025-06-20")]})
    r = planejar([{"sku": "A"}], [{"sku": "A"}], {"A": 20}, abertos=abertos)
    assert r["totais"]["pedidos_em_aberto"] == {"pedidos": 1, "unidades": 5000, "valor": 20000.0, "atrasados": 1}
    assert [a["tipo"] for a in r["alertas"]] == ["pedido_em_aberto_atrasado"]
    assert r["sugestoes"].empty  # as 5000 un do pedido atrasado chegam no dia 1 e cobrem toda a previsão


def test_pedido_em_aberto_no_prazo_nao_e_atrasado():
    abertos = pd.DataFrame({"po_id": ["P1"], "sku": ["A"], "quantidade": [30], "data_pedido": [pd.Timestamp("2025-06-28")]})
    r = planejar([{"sku": "A"}], [{"sku": "A"}], {"A": 100}, abertos=abertos)
    assert r["totais"]["pedidos_em_aberto"]["atrasados"] == 0  # chega em 03/07 (D+3)


def test_pedido_em_aberto_nao_consome_orcamento_e_aparece_a_parte():
    abertos = pd.DataFrame({"po_id": ["P1"], "sku": ["A"], "quantidade": [10], "data_pedido": [pd.Timestamp("2025-06-28")]})
    r = planejar([{"sku": "A"}], [{"sku": "A"}], {"A": 100}, abertos=abertos, orcamento=1000)
    assert r["totais"]["pedidos_em_aberto"]["valor"] == 40.0
    assert r["totais"]["dentro_do_orcamento"] + r["totais"]["saldo"] == 1000


def test_campanha_antecipa_a_compra_no_planejamento():
    campanha = {"nome": "Promo", "inicio": pd.Timestamp("2025-07-06"), "fim": pd.Timestamp("2025-07-10"),
                "fator": 3.0, "fator_bruto": 3.0, "skus_na_conta": 5, "sem_historico": False}
    sem = planejar([{"sku": "A"}], [{"sku": "A"}], {"A": 100}).get("sugestoes").iloc[0]
    com = planejar([{"sku": "A"}], [{"sku": "A"}], {"A": 100}, fatores=[campanha])["sugestoes"].iloc[0]
    assert com["data_pedido"] < sem["data_pedido"] and "Promo" in com["motivo"]


def test_alertas_de_lote_minimo_e_de_chegada_depois_do_fim_do_estoque():
    r = planejar([{"sku": "A"}], [{"sku": "A", "moq": 2000}], {"A": 100})  # lote 2000 / 10 por dia = 200 dias > 120
    tipos = {a["tipo"] for a in r["alertas"]}
    assert {"lote_minimo_acima_da_cobertura", "chegada_apos_fim_do_estoque"} <= tipos
    assert set(r["sugestoes"].iloc[0]["alertas"]) >= {"lote_minimo_acima_da_cobertura", "chegada_apos_fim_do_estoque"}


def test_reforco_do_estoque_de_seguranca_tem_prioridade_zero():
    # estoque 100 com estoque de segurança enorme e pedido em aberto cobrindo toda a demanda
    abertos = pd.DataFrame({"po_id": ["P1"], "sku": ["A"], "quantidade": [2000], "data_pedido": [pd.Timestamp("2025-06-29")]})
    r = planejar([{"sku": "A", "estoque_seguranca": 5000.0}], [{"sku": "A"}], {"A": 100}, abertos=abertos)
    s = r["sugestoes"].iloc[0]
    assert s["unidades_protegidas"] == 0 and s["prioridade"] == 0 and REFORCO in s["motivo"]


def test_margem_negativa_ou_zero_fica_fora_com_motivo_e_alerta():
    r = planejar([{"sku": "A"}, {"sku": "B"}], [{"sku": "A", "preco_venda": 4.0}, {"sku": "B", "preco_venda": 3.0}],
                 {"A": 100, "B": 100}, orcamento=1e9)
    assert set(r["sugestoes"]["situacao"]) == {"fora_do_orcamento"}
    assert set(r["sugestoes"]["motivo_orcamento"].iloc[:1]) == {"margem negativa ou zero"}
    assert {a["tipo"] for a in r["alertas"]} == {"margem_negativa_ou_zero", "chegada_apos_fim_do_estoque"}
