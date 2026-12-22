"""Simulador de nível de serviço: compara 90%, 95%, 98%, 99% e o nível por classe dos parâmetros.

Uso (dentro de backend/):
    python -m scripts.ver_simulador                       # usa dados_exemplo/
    python -m scripts.ver_simulador --nivel 97,5          # acrescenta um cenário (também aceita 97.5)
    python -m scripts.ver_simulador CODIGO_DO_SKU          # a conta de um item, cenário a cenário
    adicione --pasta CAMINHO para ler outra pasta (CSVs e parametros.json). Não usa banco.

Nada é gravado: os cenários são calculados na hora.
"""
import sys

import numpy as np

from app.calculo.simulador import NivelDeServicoInvalido, nome_do_nivel, reais
from app.servicos import simulador
from scripts.ver_sku import _data, _fmt, entradas_da_pasta, extrair_pasta


def ler_nivel(texto: str) -> float:
    """'97,5' e '97.5' são porcentagens; valores até 1 (ex.: 0,975) são tratados como fração."""
    numero = float(texto.strip().rstrip("%").replace(",", "."))
    return numero / 100 if numero > 1 else numero


def _linha(rotulo, x, largura=44):
    anterior = "-" if x["ganho_vs_anterior"] is None else reais(x["ganho_vs_anterior"])
    return (f"{rotulo:<{largura}} {reais(x['capital']):>14} {reais(x['custo_anual']):>14} {reais(x['margem_perdida_ano']):>14} "
            f"{reais(x['margem_protegida']):>14} {reais(x['custo_extra']):>14} {reais(x['ganho_liquido']):>14} {anterior:>14}")


def mostrar(tabelas, parametros, nivel_extra=None) -> int:
    r = simulador.simular_de_tabelas(tabelas, parametros, nivel_extra)
    p = r["parametros"]
    print(f"Data de referência: {_data(r['data_referencia'])} | SKUs avaliados (os mesmos das compras): {r['skus_avaliados']}")
    print(f"Custo de capital {p['custo_capital_ano']:.1%} ao ano + armazenagem {p['custo_armazenagem_mes']:.1%} ao mês "
          f"| revisão a cada {p['periodo_revisao_dias']} dias ({365 / p['periodo_revisao_dias']:.1f} ciclos por ano)")
    print(f"Referência da comparação: {nome_do_nivel(0.90)} para todos\n")
    cab = (f"{'CENÁRIO (ordenado por capital)':<44} {'capital est.seg.':>14} {'custo anual':>14} {'margem perd/ano':>14} "
           f"{'marg. protegida':>14} {'custo extra':>14} {'ganho líquido':>14} {'vs. anterior':>14}")
    print("=== TOTAL (valores por ano; margem protegida e custo extra vs. 90%, negativos quando piores) ===")
    print(cab)
    for c in r["cenarios"]:
        print(_linha(c["nome"], c["total"]))
    print("\n=== POR CLASSE ABC ===")
    for classe in "ABC":
        print(f"Classe {classe}:")
        for c in r["cenarios"]:
            nivel = nome_do_nivel(c["niveis"][classe])
            rotulo = f"  Por classe -> {nivel}" if c["id"] == "por_classe" else f"  {c['nome']}"
            print(_linha(rotulo, c["por_classe"][classe]))
    print("\n=== COMPRAS DE 90 DIAS EM CADA CENÁRIO (etapa 4 rodada com o estoque de segurança do cenário) ===")
    print(f"{'CENÁRIO':<44} {'necessidade':>14} {'dentro orçam.':>14} {'fora':>14} {'saldo':>14} {'sugestões':>10}")
    for c in r["cenarios"]:
        x = c["compras_90_dias"]
        print(f"{c['nome']:<44} {reais(x['necessidade_total']):>14} {reais(x['dentro_do_orcamento']):>14} "
              f"{reais(x['fora_do_orcamento']):>14} {reais(x['saldo']):>14} {x['sugestoes']:>10}")
    print(f"\nATENÇÃO: {r['avisos'][0]}")
    for aviso in r["avisos"][1:]:
        print(f"Aviso: {aviso}")
    print(f"\n{r['frase']}\n")
    print("Premissas:")
    for premissa in r["premissas"]:
        print(f"  - {premissa}")
    return 0


def mostrar_sku(sku, tabelas, parametros, nivel_extra=None) -> int:
    r = simulador.simular_de_tabelas(tabelas, parametros, nivel_extra)
    primeiro = next(iter(r["por_sku"].values()))
    if sku not in set(primeiro["sku"]):
        cad = tabelas["skus"].set_index("sku")
        motivo = ("não existe no cadastro" if sku not in cad.index else
                  "é descontinuado (nunca recebe compra)" if cad.loc[sku, "status"] != "ativo" else
                  "não foi avaliado nas compras (sem demanda, lead time ou leitura de estoque)")
        print(f"O SKU {motivo}; não entra no simulador.")
        return 1
    p = r["parametros"]
    base = primeiro[primeiro["sku"] == sku].iloc[0]
    print(f"=== {sku} | classe {base['classe']} ===")
    print(f"d = {_fmt(base['demanda_diaria'])} | desvio da demanda = {_fmt(base['desvio_demanda'])} | "
          f"L = {_fmt(base['lead_time'])} | desvio do lead time = {_fmt(base['desvio_lead_time'])}")
    print(f"s = raiz( L * desvio_d² + d² * desvio_L² ) = raiz( {_fmt(base['lead_time'])} * {_fmt(base['desvio_demanda'])}² "
          f"+ {_fmt(base['demanda_diaria'])}² * {_fmt(base['desvio_lead_time'])}² ) = {_fmt(base['s'])}")
    print(f"custo {reais(base['custo_unitario'])} | preço {reais(base['preco_venda'])} | margem unitária {reais(base['margem_unitaria'])}"
          f"{' (<= 0: não conta como perda)' if base['margem_unitaria'] <= 0 else ''}")
    taxa = p["custo_capital_ano"] + 12 * p["custo_armazenagem_mes"]
    print(f"custo anual = capital * ({p['custo_capital_ano']:.1%} + 12 * {p['custo_armazenagem_mes']:.1%}) = capital * {taxa:.1%} "
          f"| ciclos por ano = 365 / {p['periodo_revisao_dias']} = {365 / p['periodo_revisao_dias']:.2f}\n")
    for c in r["cenarios"]:
        x = r["por_sku"][c["id"]].set_index("sku").loc[sku]
        print(f"{c['nome']}:")
        print(f"  nível {nome_do_nivel(x['nivel'])} -> z = {_fmt(x['z'])} | estoque de segurança = z * s = {_fmt(x['estoque_seguranca'])} un "
              f"| capital = {reais(x['capital'])} | custo anual = {reais(x['custo_anual'])}")
        print(f"  falta por ciclo = s * (densidade(z) - z * (1 - acumulada(z))) = {_fmt(x['falta_por_ciclo'])} un "
              f"| margem perdida por ano = {_fmt(x['falta_por_ciclo'])} * {x['ciclos_por_ano']:.2f} * {reais(max(x['margem_unitaria'], 0))} "
              f"= {reais(x['margem_perdida_ano'])}")
    return 0


def principal(argv: list[str]) -> int:
    pasta, argv = extrair_pasta(argv)
    nivel_extra, posicionais, i = None, [], 0
    while i < len(argv):
        a = argv[i]
        if a == "--nivel" and i + 1 < len(argv):
            nivel_extra, i = ler_nivel(argv[i + 1]), i + 2
            continue
        if a.startswith("--nivel="):
            nivel_extra = ler_nivel(a.split("=", 1)[1])
        elif not a.startswith("--"):
            posicionais.append(a)
        i += 1
    if len(posicionais) > 1 or "--nivel" in argv[-1:]:
        print(__doc__)
        return 2
    tabelas, parametros = entradas_da_pasta(pasta)
    try:
        if posicionais:
            return mostrar_sku(posicionais[0], tabelas, parametros, nivel_extra)
        return mostrar(tabelas, parametros, nivel_extra)
    except NivelDeServicoInvalido as e:
        print(e)
        return 2


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
