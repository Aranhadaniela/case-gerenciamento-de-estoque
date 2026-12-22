"""Mostra, passo a passo, a conta de demanda, lead time, estoque de segurança e ponto de
pedido de UM SKU, para você conferir à mão.

Uso (dentro de backend/):
    python -m scripts.ver_sku CODIGO_DO_SKU                  # usa dados_exemplo/
    python -m scripts.ver_sku CODIGO_DO_SKU --pasta CAMINHO  # outra pasta (CSVs e parametros.json)

Não usa banco.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from app.calculo import constantes as k
from app.calculo.abc import classificar_abc
from app.calculo.demanda import intervalos_de_campanha, montar_janela
from app.calculo.estoque_seguranca import calcular_z
from app.calculo.lead_time import lead_times_recebidos
from app.dados.leitor import ARQUIVOS
from app.dados.limpeza import data_de_referencia
from app.servicos import carga_dados, parametros_estoque, parametros_servico
from scripts.gerar_exemplo import PASTA_PADRAO, garantir_exemplo


def _nan(x):
    return x is None or (isinstance(x, float) and np.isnan(x))


def _fmt(x, casas=4):
    return "vazio" if _nan(x) else f"{x:.{casas}f}"


def _data(d):
    return d.strftime("%Y-%m-%d")


def extrair_pasta(argv: list[str]) -> tuple[Path, list[str]]:
    """Separa `--pasta CAMINHO` (padrão: dados_exemplo/) dos outros argumentos."""
    resto, pasta, argv = [], PASTA_PADRAO, iter(argv)
    for a in argv:
        if a == "--pasta":
            pasta = Path(next(argv, ""))
        elif a.startswith("--pasta="):
            pasta = Path(a.split("=", 1)[1])
        else:
            resto.append(a)
    return pasta, resto


def entradas_da_pasta(pasta: Path = PASTA_PADRAO):
    """Os 5 CSVs e o parametros.json da pasta, sem banco."""
    if pasta == PASTA_PADRAO:
        garantir_exemplo()
    if not (pasta / "parametros.json").is_file():
        raise SystemExit("A pasta precisa existir e ter os 5 CSVs e o parametros.json.")
    conteudos = {arq: (pasta / arq).read_bytes() for arq, _ in ARQUIVOS.values() if (pasta / arq).exists()}
    tabelas, erros, _ = carga_dados.processar(conteudos)
    if erros:
        raise SystemExit(f"Os CSVs da pasta têm {len(erros)} erro(s): envie-os em POST /api/dados para ver quais.")
    return tabelas, parametros_servico.parametros_de_json((pasta / "parametros.json").read_bytes())


def mostrar(sku: str, tabelas: dict, parametros) -> int:
    skus = tabelas["skus"].set_index("sku")
    if sku not in skus.index:
        print("SKU não encontrado no cadastro.")
        return 1
    lista_skus = list(skus.index)
    data_ref = data_de_referencia(tabelas["vendas"], tabelas["estoque"])
    resultado, _ = parametros_estoque.calcular_de_tabelas(tabelas, parametros)
    r = resultado.set_index("sku").loc[sku]
    campanhas = [(c.inicio, c.fim) for c in parametros.campanhas]

    print(f"=== {sku} | status: {skus.loc[sku, 'status']} | fornecedor: {skus.loc[sku, 'fornecedor']} "
          f"| data de referência: {_data(data_ref)} ===")

    # Passo 1: classe ABC
    abc = classificar_abc(lista_skus, tabelas["vendas"], data_ref).set_index("sku")
    inicio_abc = data_ref - pd.Timedelta(days=k.JANELA_ABC_DIAS - 1)
    print(f"\nPASSO 1 - Classe ABC (receita de {_data(inicio_abc)} a {_data(data_ref)}, {k.JANELA_ABC_DIAS} dias)")
    print(f"  receita do SKU:                      {_fmt(abc.loc[sku, 'receita_180d'], 2)}")
    print(f"  receita total de todos os SKUs:      {_fmt(abc['receita_180d'].sum(), 2)}")
    print(f"  acumulado dos SKUs maiores que ele:  {_fmt(abc.loc[sku, 'fracao_acumulada_antes'] * 100, 2)}%")
    print(f"  regra: A se < {k.CORTE_ABC_A:.0%}, B se < {k.CORTE_ABC_B:.0%}, senão C (sem receita = C)")
    print(f"  => classe {r['classe']}")

    # Passo 2: demanda
    janela = montar_janela(lista_skus, tabelas["vendas"], tabelas["estoque"], campanhas, data_ref)
    j = janela[janela["sku"] == sku]
    print(f"\nPASSO 2 - Demanda ({k.JANELA_DEMANDA_DIAS} dias: {_data(j['data'].min())} a {_data(j['data'].max())})")
    print(f"  dias na janela: {len(j)}")
    print(f"  fora por ruptura (saldo 0): {r['dias_ruptura']} | por ajuste (conta negativa): {r['dias_ajustados']}"
          f" | por campanha: {r['dias_campanha']} | sem leitura de estoque: {r['dias_sem_leitura']}")
    for ini, fim in intervalos_de_campanha(campanhas):
        if fim >= j["data"].min() and ini <= j["data"].max():
            print(f"  campanha excluída que cai na janela: {_data(ini)} a {_data(fim)}")
    print(f"  dias válidos: {r['dias_validos']}")
    if r["sem_dados_demanda"]:
        print("  => sem_dados_demanda: nenhum dia válido, a demanda é DESCONHECIDA (não é zero)")
    else:
        v = j[j["valido"]]["unidades_vendidas"]
        print(f"  unidades vendidas nos dias válidos: {int(v.sum())} (dias sem venda contam como 0)")
        print(f"  d = {int(v.sum())} / {len(v)} = {_fmt(r['demanda_diaria'])} unidades por dia")
        quadrados = float(((v - v.mean()) ** 2).sum())
        if len(v) > 1:
            print(f"  desvio amostral = raiz( soma dos quadrados {_fmt(quadrados)} / ({len(v)} - 1) ) "
                  f"= {_fmt(r['desvio_demanda'])}")
        else:
            print(f"  desvio = 0 (só 1 dia válido)")
        if r["pouco_historico"]:
            print(f"  ATENÇÃO: pouco histórico (menos de {k.MIN_DIAS_VALIDOS_DEMANDA} dias válidos)")

    # Passo 3: lead time
    print(f"\nPASSO 3 - Lead time (dias entre pedido e recebimento)")
    print(f"  pedidos recebidos do SKU: {r['pedidos_sku']} (mínimo para usar o SKU: {k.MIN_PEDIDOS_LEAD_TIME_SKU})")
    recebidas = lead_times_recebidos(tabelas["compras"])
    if r["fonte_lead_time"] == "sku":
        valores = recebidas[recebidas["sku"] == sku]["lead_time"].tolist()
        print(f"  fonte: SKU | lead times: {valores[:30]}")
    elif r["fonte_lead_time"] == "fornecedor":
        print(f"  fonte: FORNECEDOR ({r['fornecedor']}) com {r['pedidos_fornecedor']} pedidos recebidos")
    else:
        print("  fonte: sem_dados (nem o SKU nem o fornecedor têm pedido recebido)")
    print(f"  L = {_fmt(r['lead_time'])} dias | desvio do lead time = {_fmt(r['desvio_lead_time'])}")

    # Passo 4 e 5: estoque de segurança e ponto de pedido
    z = calcular_z(r["nivel_servico"])
    print(f"\nPASSO 4 - Estoque de segurança")
    print(f"  nível de serviço da classe {r['classe']}: {r['nivel_servico']:.1%}  =>  z = {_fmt(z)}")
    if _nan(r["estoque_seguranca"]):
        print("  => vazio: falta demanda conhecida ou lead time")
    elif r["demanda_diaria"] == 0:
        print("  => 0: sem vendas nos dias válidos")
    else:
        print(f"  ES = z * raiz( L * desvio_d² + d² * desvio_L² )")
        print(f"     = {_fmt(z)} * raiz( {_fmt(r['lead_time'])} * {_fmt(r['desvio_demanda'])}² "
              f"+ {_fmt(r['demanda_diaria'])}² * {_fmt(r['desvio_lead_time'])}² )")
        print(f"     = {_fmt(r['estoque_seguranca'])} unidades")

    print(f"\nPASSO 5 - Ponto de pedido")
    if r["status"] == "descontinuado":
        print("  => vazio: item descontinuado nunca recebe sugestão de compra")
    elif _nan(r["ponto_pedido"]):
        print("  => vazio: falta demanda conhecida ou lead time")
    else:
        print(f"  PP = d * L + ES = {_fmt(r['demanda_diaria'])} * {_fmt(r['lead_time'])} "
              f"+ {_fmt(r['estoque_seguranca'])} = {_fmt(r['ponto_pedido'])} unidades")
    return 0


def principal(argv: list[str]) -> int:
    pasta, argv = extrair_pasta(argv)
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    tabelas, parametros = entradas_da_pasta(pasta)
    return mostrar(args[0], tabelas, parametros)


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
