"""Compras sugeridas para 90 dias: totais e, com um código de SKU, a simulação dia a dia.

Uso (dentro de backend/):
    python -m scripts.ver_compras                 # totais, com dados_exemplo/
    python -m scripts.ver_compras CODIGO_DO_SKU   # simulação daquele item
    adicione --pasta CAMINHO para ler outra pasta (CSVs e parametros.json). Não usa banco.

A simulação supõe que TODAS as sugestões serão compradas (mede a necessidade total);
o orçamento é aplicado depois, escolhendo por prioridade.
"""
import sys
from collections import Counter

import pandas as pd

from app.calculo import constantes as k
from app.servicos import compras
from scripts.ver_sku import _data, _fmt, _nan, entradas_da_pasta, extrair_pasta
from scripts.ver_totais import _reais


def _bloco(titulo, d):
    print(f"{titulo}:")
    for nome, x in d.items():
        print(f"  {nome}: {x['sugestoes']} sugestões | necessidade {_reais(x['necessidade'])} | dentro {_reais(x['dentro'])} "
              f"| fora {_reais(x['fora'])} | margem protegida {_reais(x['margem_protegida'])}")


def mostrar_totais(tabelas, parametros) -> int:
    r = compras.calcular_de_tabelas(tabelas, parametros)
    t = r["totais"]
    print(f"Data de referência: {_data(r['data_referencia'])} | período: {k.DIAS_PROJECAO_COMPRAS} dias a partir do dia seguinte")
    print("(a simulação supõe que todas as sugestões serão compradas; o orçamento é aplicado depois)\n")
    print("=== CAMPANHAS (fator estimado com o ano anterior) ===")
    for f in r["fatores_campanha"]:
        bruto = "sem histórico" if f["fator_bruto"] is None else f"bruto {f['fator_bruto']:.3f}"
        print(f"  {f['nome']} ({_data(f['inicio'])} a {_data(f['fim'])}): fator {f['fator']:.3f} ({bruto}) | SKUs na conta: {f['skus_na_conta']}")
    print("\n=== ORÇAMENTO ===")
    print(f"Orçamento de {k.DIAS_PROJECAO_COMPRAS} dias: {_reais(t['orcamento'])}")
    print(f"Necessidade total: {_reais(t['necessidade_total'])} ({t['sugestoes']} sugestões em {t['skus_com_sugestao']} SKUs)")
    print(f"  dentro do orçamento: {_reais(t['dentro_do_orcamento'])} ({t['sugestoes_dentro']} sugestões)")
    print(f"  fora do orçamento:   {_reais(t['fora_do_orcamento'])} ({t['sugestoes_fora']} sugestões)")
    print(f"  saldo do orçamento:  {_reais(t['saldo'])}")
    print(f"Margem protegida (dentro): {_reais(t['margem_protegida'])} | margem em risco (fora): {_reais(t['margem_em_risco'])}")
    print(f"SKUs com todas as compras dentro do orçamento: {t['skus_todas_aprovadas']} | só parte: {t['skus_parte_aprovada']} "
          f"| nenhuma: {t['skus_nenhuma_aprovada']}")
    a = t["pedidos_em_aberto"]
    print(f"Pedidos em aberto (já assumidos, fora do orçamento): {a['pedidos']} pedidos, {a['unidades']} un, "
          f"{_reais(a['valor'])} | atrasados: {a['atrasados']}\n")
    _bloco("Por mês do pedido", t["por_mes"])
    _bloco("Por fornecedor", t["por_fornecedor"])
    _bloco("Por classe", t["por_classe"])
    na = r["nao_avaliados"]
    print(f"\nSKUs avaliados: {r['skus_avaliados']} | não avaliados: {len(na)} "
          f"| descontinuados (nunca recebem compra): {r['descontinuados_ignorados']}")
    for motivo, n in Counter(na["motivo"]).items():
        print(f"  não avaliado, {motivo}: {n}")
    print("Alertas:", dict(Counter(a["tipo"] for a in r["alertas"])) or "nenhum")
    return 0


def mostrar_sku(sku, tabelas, parametros) -> int:
    skus = tabelas["skus"].set_index("sku")
    if sku not in skus.index:
        print("SKU não encontrado no cadastro.")
        return 1
    s = skus.loc[sku]
    r = compras.calcular_de_tabelas(tabelas, parametros, trilha_skus=[sku])
    print(f"=== {sku} | status: {s['status']} | custo {_reais(s['custo_unitario'])} | preço {_reais(s['preco_venda'])} "
          f"| compra em {s['unidade_compra']}, moq {s['moq']} ===")
    if s["status"] != "ativo":
        print("Descontinuado: nunca recebe sugestão de compra.")
        return 0
    if sku in set(r["nao_avaliados"]["sku"]):
        print("NÃO AVALIADO:", r["nao_avaliados"].set_index("sku").loc[sku, "motivo"])
        return 0
    tr = r["trilhas"][sku]
    sug = r["sugestoes"][r["sugestoes"]["sku"] == sku]
    print(f"Regra do dia: posição (estoque do fim do dia anterior + a caminho) <= previsão do lead time + estoque de segurança "
          f"=> compra de (previsão de lead time + revisão + estoque de segurança - posição), em múltiplos do lote.")
    print(f"Previsão = demanda diária * fator da campanha nos dias de campanha. Estoque inicial: {tr.iloc[0]['posicao_manha']:.0f} "
          f"(posição na manhã do 1º dia).\n")
    print("data        previsão  posição(manhã)  ponto de pedido  chegou  pedido  estoque(fim)")
    for _, d in tr.iterrows():
        if d["dia"] < 3 or d["pedido"] > 0 or d["chegou"] > 0 or d["estoque_fim"] == 0:
            print(f"{_data(d['data'])}  {d['previsao']:8.2f}  {d['posicao_manha']:14.1f}  {d['ponto_pedido']:15.1f}  "
                  f"{d['chegou']:6.0f}  {d['pedido']:6.0f}  {d['estoque_fim']:12.1f}")
    print("(só os 3 primeiros dias e os dias com pedido, chegada ou estoque zerado)\n")
    if sug.empty:
        print("Nenhuma compra sugerida nos 90 dias.")
    for _, x in sug.iterrows():
        print(f"Sugestão {x['ordem_no_sku']}: pedir em {_data(x['data_pedido'])}, chega em {_data(x['chegada_prevista'])} | "
              f"{x['quantidade_unidades']} un ({x['quantidade_unidade_compra']} {x['unidade_compra']}) | valor {_reais(x['valor'])}")
        print(f"   protegidas {_fmt(x['unidades_protegidas'], 1)} un * margem unitária {_reais(x['margem_unitaria'])} "
              f"= margem protegida {_reais(x['margem_protegida'])} | prioridade {_fmt(x['prioridade'], 4)}")
        print(f"   {x['motivo']}")
        print(f"   {x['situacao']}" + (f" ({x['motivo_orcamento']})" if x["motivo_orcamento"] else "")
              + (f" | alertas: {', '.join(x['alertas'])}" if x["alertas"] else ""))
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
