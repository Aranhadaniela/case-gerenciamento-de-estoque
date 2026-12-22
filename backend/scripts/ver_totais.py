"""Totais de ruptura (venda perdida) e de estoque parado. Com um código de SKU, mostra a conta
daquele item, passo a passo.

Uso (dentro de backend/):
    python -m scripts.ver_totais                    # totais, com dados_exemplo/
    python -m scripts.ver_totais CODIGO_DO_SKU      # a conta de um item
    adicione --pasta CAMINHO para ler outra pasta (CSVs e parametros.json). Não usa banco.
"""
import sys

import numpy as np
import pandas as pd

from app.calculo import constantes as k
from app.calculo.estoque_parado import COBERTURA, DESCONTINUADO, SEM_VENDA
from app.servicos import estoque_parado, rupturas
from scripts.ver_sku import _data, _fmt, _nan, entradas_da_pasta, extrair_pasta

ROTULO_MOTIVO = {DESCONTINUADO: "1. Descontinuado com estoque", SEM_VENDA: "2. Sem venda há 90 dias, com estoque",
                 COBERTURA: "3. Cobertura acima do limite"}


def _reais(x):
    return "vazio" if _nan(x) else f"R$ {x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def mostrar_totais(tabelas, parametros) -> int:
    rup = rupturas.calcular_de_tabelas(tabelas, parametros)
    par = estoque_parado.calcular_de_tabelas(tabelas, parametros)
    print(f"Data de referência: {_data(rup['data_referencia'])}\n")

    print("=== RUPTURA E VENDA PERDIDA (ESTIMATIVA, só SKUs ativos) ===")
    t = rup["totais"]
    for rotulo, chave in (("Todo o histórico", "historico"), (f"Últimos {k.RECENTE_VENDA_PERDIDA_DIAS} dias", "ultimos_90_dias")):
        x = t[chave]
        print(f"{rotulo}:")
        print(f"  dias de ruptura: {x['dias_ruptura']} (dias sem estimativa: {x['dias_sem_estimativa']}; "
              f"em dia de campanha: {x['dias_ruptura_em_campanha']})")
        print(f"  unidades perdidas: {x['unidades_perdidas']:.1f} | receita: {_reais(x['receita_perdida'])} "
              f"| margem: {_reais(x['margem_perdida'])}")
    print(f"SKUs com ruptura: {t['skus_com_ruptura']}")
    print(f"AVISO: {t['observacao']}\n")

    print("=== ESTOQUE PARADO ===")
    p = par["totais"]
    print(f"Capital em estoque (todos os SKUs): {_reais(p['capital_estoque_total'])}")
    print(f"SKUs parados: {p['skus_parados']} | capital desses SKUs: {_reais(p['capital_dos_skus_parados'])} "
          f"| excedente: {_reais(p['excedente_total'])}")
    print(f"Custo anual de manter (capital total dos parados): {_reais(p['custo_anual_manter'])}")
    for motivo, x in p["por_motivo"].items():
        print(f"  {ROTULO_MOTIVO[motivo]}: {x['skus']} SKUs | capital {_reais(x['capital'])} "
              f"| excedente {_reais(x['excedente_valor'])}")
    print(f"Itens novos (primeira leitura há menos de {k.DIAS_ITEM_NOVO} dias) entre os parados: {p['skus_item_novo']}")
    print(f"Não avaliados (ativo com estoque, cobertura vazia): {p['nao_avaliados']['skus']} SKUs "
          f"| capital {_reais(p['nao_avaliados']['capital'])} (fora do capital parado)")
    print(f"Parados com preço mínimo abaixo do custo: {p['skus_preco_minimo_abaixo_do_custo']}")
    return 0


def mostrar_sku(sku, tabelas, parametros) -> int:
    skus = tabelas["skus"].set_index("sku")
    if sku not in skus.index:
        print("SKU não encontrado no cadastro.")
        return 1
    s = skus.loc[sku]
    print(f"=== {sku} | status: {s['status']} | custo: {_reais(s['custo_unitario'])} | preço: {_reais(s['preco_venda'])} ===")

    print("\nVENDA PERDIDA (estimativa)")
    if s["status"] != "ativo":
        print("  não se aplica: só SKUs ativos entram na venda perdida")
    else:
        rup = rupturas.calcular_de_tabelas(tabelas, parametros)
        dias = rup["dias"][rup["dias"]["sku"] == sku]
        print(f"  dias de ruptura (saldo 0 no fim do dia): {len(dias)}")
        print(f"  para cada um: demanda estimada = média dos dias válidos até {k.JANELA_VENDA_PERDIDA_DIAS} dias "
              f"antes e depois (mínimo {k.MIN_DIAS_VALIDOS_VENDA_PERDIDA} dias válidos)")
        for _, d in dias.head(40).iterrows():
            est = "sem estimativa" if d["sem_estimativa"] else (
                f"estimada {_fmt(d['demanda_estimada'], 2)} - vendido {int(d['vendido'])} "
                f"= perdeu {_fmt(d['unidades_perdidas'], 2)}")
            camp = " [dia de campanha: subestimado]" if d["campanha"] else ""
            print(f"    {_data(d['data'])}: {d['dias_validos_intervalo']} dias válidos -> {est}{camp}")
        if len(dias) > 40:
            print(f"    ... e mais {len(dias) - 40} dias")
        linha = rup["por_sku"][rup["por_sku"]["sku"] == sku]
        if not linha.empty:
            r = linha.iloc[0]
            margem_un = s["preco_venda"] - s["custo_unitario"]
            for rotulo, suf in (("Todo o histórico", ""), (f"Últimos {k.RECENTE_VENDA_PERDIDA_DIAS} dias", "_90d")):
                print(f"  {rotulo}: {r['dias_ruptura' + suf]} dias, {r['dias_sem_estimativa' + suf]} sem estimativa | "
                      f"{_fmt(r['unidades_perdidas' + suf], 2)} un * preço {_reais(s['preco_venda'])} = "
                      f"{_reais(r['receita_perdida' + suf])} | * margem unitária {_reais(margem_un)} = "
                      f"{_reais(r['margem_perdida' + suf])}")
            if r["margem_unitaria_negativa"]:
                print("  ATENÇÃO: preço de venda abaixo do custo (margem negativa)")

    print("\nESTOQUE PARADO")
    par = estoque_parado.calcular_de_tabelas(tabelas, parametros)
    linha = par["detalhe"][par["detalhe"]["sku"] == sku]
    if linha.empty:
        print("  não está parado nem 'não avaliado' (estoque saudável ou zerado)")
        return 0
    r = linha.iloc[0]
    print(f"  estoque atual: {r['estoque_atual']} un | capital = {r['estoque_atual']} * {_reais(r['custo_unitario'])} "
          f"= {_reais(r['capital'])}")
    print(f"  última venda: {'nunca' if pd.isna(r['ultima_venda']) else _data(r['ultima_venda'])} "
          f"(há {_fmt(r['dias_sem_venda'], 0)} dias; limite {k.DIAS_SEM_VENDA_PARADO})")
    print(f"  demanda diária: {_fmt(r['demanda_diaria'])} | cobertura = estoque / demanda = {_fmt(r['cobertura_dias'], 1)} dias "
          f"(limite {parametros.limite_cobertura_dias})")
    if r["item_novo"]:
        print(f"  ITEM NOVO: primeira leitura de estoque há menos de {k.DIAS_ITEM_NOVO} dias; avalie com cuidado")
    if r["situacao"] == "nao_avaliado":
        print("  NÃO AVALIADO: ativo, com estoque, venda recente e demanda desconhecida. Fora do capital parado.")
        return 0
    print(f"  motivo: {ROTULO_MOTIVO[r['motivo']]}")
    if r["motivo"] == COBERTURA:
        print(f"  excedente = estoque - limite * demanda = {r['estoque_atual']} - {parametros.limite_cobertura_dias} * "
              f"{_fmt(r['demanda_diaria'])} = {_fmt(r['excedente_unidades'], 2)} un")
    else:
        print(f"  excedente = todo o estoque = {r['excedente_unidades']:.0f} un")
    print(f"  excedente em R$ = {_fmt(r['excedente_unidades'], 2)} * {_reais(r['custo_unitario'])} = {_reais(r['excedente_valor'])}")
    taxa = parametros.custo_capital_ano + 12 * parametros.custo_armazenagem_mes
    print(f"  custo anual de manter = capital * (custo de capital {parametros.custo_capital_ano:.2%} + 12 * "
          f"armazenagem {parametros.custo_armazenagem_mes:.2%}) = {_reais(r['capital'])} * {taxa:.2%} = {_reais(r['custo_anual_manter'])}")
    print(f"  ação sugerida: {r['acao_sugerida']} | status registrado: {r['acao_status']}")
    print(f"  preço mínimo = {_reais(r['preco_venda'])} * (1 - {parametros.desconto_maximo:.0%}) = {_reais(r['preco_minimo'])}")
    if r["preco_minimo_abaixo_do_custo"]:
        print(f"  ATENÇÃO: o preço mínimo fica abaixo do custo ({_reais(r['custo_unitario'])})")
    return 0


def principal(argv: list[str]) -> int:
    pasta, argv = extrair_pasta(argv)
    args = [a for a in argv if not a.startswith("--")]
    if len(args) > 1:
        print(__doc__)
        return 2
    tabelas, parametros = entradas_da_pasta(pasta)
    return mostrar_sku(args[0], tabelas, parametros) if args else mostrar_totais(tabelas, parametros)


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
