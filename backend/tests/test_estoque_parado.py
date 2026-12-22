"""Estoque parado com SKUs montados à mão. Data de referência: 2025-12-31."""
import numpy as np
import pandas as pd
import pytest

from app.calculo.estoque_parado import (COBERTURA, DESCONTINUADO, LIQUIDAR, PAUSAR, SEM_VENDA,
                                        classificar_estoque_parado)

REF = pd.Timestamp("2025-12-31")
LIMITE, DESCONTO, CAPITAL, ARMAZ = 30, 0.30, 0.12, 0.01


def antes(dias):
    return REF - pd.Timedelta(days=dias)


def caso(sku, estoque=100, status="ativo", demanda=1.0, ultima_venda_ha=5, primeira_leitura_ha=300,
         custo=10.0, preco=20.0):
    """Um SKU: devolve as linhas para cada tabela."""
    est = pd.DataFrame({"sku": sku, "data": [antes(primeira_leitura_ha), REF],
                        "estoque_disponivel": [5, estoque]})
    vendas = (pd.DataFrame({"sku": [sku], "data": [antes(ultima_venda_ha)], "unidades_vendidas": [1]})
              if ultima_venda_ha is not None else pd.DataFrame(columns=["sku", "data", "unidades_vendidas"]))
    return ({"sku": sku, "status": status, "custo_unitario": custo, "preco_venda": preco}, est, vendas,
            {"sku": sku, "demanda_diaria": demanda})


def rodar(*casos):
    skus = pd.DataFrame([c[0] for c in casos])
    est = pd.concat([c[1] for c in casos], ignore_index=True)
    vendas = pd.concat([c[2] for c in casos], ignore_index=True)
    vendas["data"] = pd.to_datetime(vendas["data"])
    dem = pd.DataFrame([c[3] for c in casos])
    return classificar_estoque_parado(skus, est, vendas, dem, REF, LIMITE, DESCONTO, CAPITAL, ARMAZ)


def linha(detalhe, sku):
    return detalhe.set_index("sku").loc[sku]


def test_um_sku_em_cada_motivo_e_um_saudavel():
    d, t = rodar(
        caso("DESC", status="descontinuado", estoque=50),
        caso("SEMVENDA", ultima_venda_ha=120, estoque=40, demanda=1.0),
        caso("COBERT", estoque=100, demanda=2.0),          # cobertura 50 dias > 30
        caso("SAUDAVEL", estoque=40, demanda=2.0),         # cobertura 20 dias
    )
    assert linha(d, "DESC")["motivo"] == DESCONTINUADO and linha(d, "DESC")["acao_sugerida"] == LIQUIDAR
    assert linha(d, "SEMVENDA")["motivo"] == SEM_VENDA and linha(d, "SEMVENDA")["acao_sugerida"] == LIQUIDAR
    assert linha(d, "COBERT")["motivo"] == COBERTURA and linha(d, "COBERT")["acao_sugerida"] == PAUSAR
    assert "SAUDAVEL" not in set(d["sku"])
    assert {m: x["skus"] for m, x in t["por_motivo"].items()} == {DESCONTINUADO: 1, SEM_VENDA: 1, COBERTURA: 1}
    assert t["skus_parados"] == 3


def test_so_um_motivo_por_sku_vale_o_primeiro():
    # descontinuado E sem venda há 200 dias E cobertura alta: fica só o motivo 1
    d, t = rodar(caso("X", status="descontinuado", ultima_venda_ha=200, estoque=100, demanda=1.0))
    assert list(d["motivo"]) == [DESCONTINUADO] and t["skus_parados"] == 1
    # sem venda há 200 dias E cobertura alta: fica o motivo 2
    d, _ = rodar(caso("Y", ultima_venda_ha=200, estoque=100, demanda=1.0))
    assert list(d["motivo"]) == [SEM_VENDA]


def test_cobertura_exatamente_no_limite_nao_e_parado():
    # 60 un / 2 por dia = 30 dias = limite
    d, _ = rodar(caso("L", estoque=60, demanda=2.0))
    assert d.empty
    d, _ = rodar(caso("L", estoque=62, demanda=2.0))  # 31 dias: passa
    assert list(d["motivo"]) == [COBERTURA]


def test_ultima_venda_ha_89_dias_nao_e_parado_e_ha_90_e():
    d89, _ = rodar(caso("A", ultima_venda_ha=89, estoque=10, demanda=1.0))
    d90, _ = rodar(caso("B", ultima_venda_ha=90, estoque=10, demanda=1.0))
    assert d89.empty
    assert list(d90["motivo"]) == [SEM_VENDA]


def test_nunca_vendeu_com_estoque_e_sem_venda():
    d, _ = rodar(caso("N", ultima_venda_ha=None, estoque=10, demanda=0.0))
    assert list(d["motivo"]) == [SEM_VENDA]


def test_sem_estoque_nao_entra_nem_descontinuado():
    d, t = rodar(caso("D0", status="descontinuado", estoque=0), caso("V0", ultima_venda_ha=300, estoque=0))
    assert d.empty and t["skus_parados"] == 0


def test_excedente_total_nos_motivos_1_e_2_e_so_o_que_passa_no_motivo_3():
    d, t = rodar(
        caso("DESC", status="descontinuado", estoque=50, custo=10.0),
        caso("COBERT", estoque=100, demanda=2.0, custo=4.0),  # limite 30 * 2 = 60 de cobertura -> excedem 40
    )
    assert linha(d, "DESC")["excedente_unidades"] == 50 and linha(d, "DESC")["excedente_valor"] == 500
    c = linha(d, "COBERT")
    assert c["excedente_unidades"] == 40 and c["excedente_valor"] == 160 and c["capital"] == 400
    assert t["excedente_total"] == 660 and t["capital_dos_skus_parados"] == 900


def test_custo_anual_de_manter_usa_o_capital_total():
    # capital 1000 * (0,12 + 12 * 0,01) = 1000 * 0,24 = 240 (mesmo no motivo 3, onde o excedente é menor)
    d, t = rodar(caso("COBERT", estoque=100, demanda=2.0, custo=10.0))
    assert linha(d, "COBERT")["custo_anual_manter"] == pytest.approx(240)
    assert t["custo_anual_manter"] == pytest.approx(240)


def test_preco_minimo_e_aviso_de_abaixo_do_custo():
    # preço 10 com 30% de desconto = 7. Custo 8 -> abaixo do custo; custo 6 -> ok.
    d, t = rodar(caso("CARO", status="descontinuado", preco=10.0, custo=8.0),
                 caso("OK", status="descontinuado", preco=10.0, custo=6.0))
    assert linha(d, "CARO")["preco_minimo"] == pytest.approx(7) and linha(d, "CARO")["preco_minimo_abaixo_do_custo"]
    assert not linha(d, "OK")["preco_minimo_abaixo_do_custo"]
    assert t["skus_preco_minimo_abaixo_do_custo"] == 1


def test_demanda_desconhecida_ou_zero_deixa_cobertura_vazia_nunca_zero_nem_infinito():
    d, _ = rodar(caso("DESC", status="descontinuado", demanda=np.nan),
                 caso("ZERO", ultima_venda_ha=300, demanda=0.0))
    assert d["cobertura_dias"].isna().all()
    assert not np.isinf(d["cobertura_dias"].fillna(0)).any()


def test_ativo_com_estoque_venda_recente_e_cobertura_vazia_e_nao_avaliado():
    d, t = rodar(caso("NA1", demanda=np.nan, estoque=200, custo=5.0),   # demanda desconhecida
                 caso("NA2", demanda=0.0, estoque=100, custo=2.0))       # demanda zero com venda recente
    assert set(d["situacao"]) == {"nao_avaliado"}
    assert t["nao_avaliados"] == {"skus": 2, "capital": 1200.0}
    assert t["skus_parados"] == 0 and t["capital_dos_skus_parados"] == 0  # fora do capital parado
    assert d["acao_sugerida"].isna().all() and d["excedente_valor"].isna().all()


def test_ativo_sem_estoque_e_cobertura_vazia_nao_e_nao_avaliado():
    d, t = rodar(caso("Z", demanda=np.nan, estoque=0))
    assert d.empty and t["nao_avaliados"]["skus"] == 0


def test_item_novo_so_marca_e_continua_classificado():
    # primeira leitura há 89 dias = novo; há 90 = não é novo
    d, t = rodar(caso("N89", status="descontinuado", primeira_leitura_ha=89),
                 caso("N90", status="descontinuado", primeira_leitura_ha=90))
    assert linha(d, "N89")["item_novo"] and not linha(d, "N90")["item_novo"]
    assert linha(d, "N89")["motivo"] == DESCONTINUADO
    assert t["skus_item_novo"] == 1


def test_totais_com_contagem_por_motivo_e_capital_total_do_estoque():
    d, t = rodar(caso("A", status="descontinuado", estoque=10, custo=1.0),
                 caso("B", status="descontinuado", estoque=20, custo=1.0),
                 caso("C", ultima_venda_ha=100, estoque=30, custo=1.0),
                 caso("SAUDAVEL", estoque=5, custo=1.0, demanda=1.0))
    assert t["por_motivo"][DESCONTINUADO]["skus"] == 2 and t["por_motivo"][SEM_VENDA]["skus"] == 1
    assert t["por_motivo"][COBERTURA]["skus"] == 0
    assert t["capital_estoque_total"] == 65 and t["capital_dos_skus_parados"] == 60


def test_sem_nenhum_parado_nao_quebra():
    d, t = rodar(caso("SAUDAVEL", estoque=5, demanda=1.0))
    assert d.empty and t["skus_parados"] == 0 and t["excedente_total"] == 0
