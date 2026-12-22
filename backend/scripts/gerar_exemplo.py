"""Gera os dados FICTÍCIOS de dados_exemplo/ (semente fixa: sempre o mesmo resultado).
Os CSVs não ficam no repositório: são criados por este script.

Uso (dentro de backend/):  python -m scripts.gerar_exemplo [pasta_de_saida]

Casos incluídos de propósito: ruptura, item parado, descontinuado com estoque, SKU sem
vendas, SKU sem compras, compra em caixa, pedido em aberto, dias sem leitura, campanhas
no ano anterior, vendas duplicadas e estoques negativos.
"""
import csv
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from app.dados.leitor import ARQUIVOS

SEMENTE = 20240601
INICIO = date(2025, 1, 1)
FIM = date(2026, 6, 30)  # 18 meses de histórico
PASTA_PADRAO = Path(__file__).resolve().parents[2] / "dados_exemplo"

# Campanhas do ANO ANTERIOR: aumentam a demanda no histórico. Os parâmetros cadastram as
# futuras (mesmas datas um ano depois), como no uso real.
CAMPANHAS = [
    ("Liquida Inverno", date(2025, 8, 10), date(2025, 8, 17)),
    ("Black Friday", date(2025, 11, 20), date(2025, 11, 30)),
]
CENARIOS = (["normal"] * 17 + ["caixa"] * 4 + ["ruptura"] * 3 + ["parado"] * 2
            + ["descontinuado_com_estoque"] * 2 + ["sem_vendas", "sem_compras"])
CATEGORIAS = ["Casa", "Beleza", "Esporte", "Pet"]
ALTA_DEMANDA_CAMPANHA = 1.8


def _dias():
    return [INICIO + timedelta(days=i) for i in range((FIM - INICIO).days + 1)]


def _em_campanha(dia):
    return any(ini <= dia <= fim for _, ini, fim in CAMPANHAS)


def _definir_skus(rng):
    skus = []
    for i, cenario in enumerate(CENARIOS, start=1):
        custo = round(float(rng.uniform(5, 80)), 2)
        caixa = cenario == "caixa"
        skus.append({
            "sku": f"SKU-{i:03d}",
            "marca": f"Marca {int(rng.integers(1, 6))}",
            "descricao": f"Produto fictício {i}",
            "categoria": CATEGORIAS[i % len(CATEGORIAS)],
            "status": "descontinuado" if cenario == "descontinuado_com_estoque" else "ativo",
            "custo": custo,
            "preco": round(custo * float(rng.uniform(1.3, 2.2)), 2),
            "fornecedor": "F01" if i % 2 else "F02",
            "caixa": caixa,
            "moq": int(rng.choice([2, 5])) if caixa else int(rng.choice([10, 20, 50])),
            "demanda": round(float(rng.uniform(0.5, 12)), 2),
            "lead_time": int(rng.integers(5, 26)),
            "cenario": cenario,
        })
    return skus


def _simular(rng, s):
    """Simula dia a dia um SKU. Devolve (vendas, leituras, pedidos)."""
    d, lead = s["demanda"], s["lead_time"]
    if s["cenario"] == "sem_compras":
        d = 0.4
    por_unidade = 12 if s["caixa"] else 1
    estoque = int(d * lead * 2 + 20)
    if s["cenario"] == "sem_compras":
        estoque = 400
    pendentes: list[dict] = []
    vendas, leituras, pedidos = [], [], []
    inicio_ruptura = FIM - timedelta(days=150 + 8 * int(s["sku"][-3:]) % 20)
    fim_ruptura = inicio_ruptura + timedelta(days=50)

    def pedir(dia, unidades_desejadas):
        if s["caixa"]:
            quantidade = max(s["moq"], math.ceil(unidades_desejadas / 12))
        else:
            quantidade = max(s["moq"], math.ceil(unidades_desejadas / s["moq"]) * s["moq"])
        chegada = dia + timedelta(days=max(2, int(round(rng.normal(lead, 2)))))
        pedido = {"po_id": f"PO-{s['sku'][-3:]}-{len(pedidos) + 1:02d}", "data_pedido": dia,
                  "chegada": chegada, "quantidade": quantidade,
                  "unidade": "cx 12 un" if s["caixa"] else "un"}
        pedidos.append(pedido)
        pendentes.append({"chegada": chegada, "unidades": quantidade * por_unidade})

    for dia in _dias():
        recebido = sum(p["unidades"] for p in pendentes if p["chegada"] == dia)
        pendentes = [p for p in pendentes if p["chegada"] != dia]

        media = d
        if s["cenario"] == "sem_vendas":
            media = 0
        if s["cenario"] == "parado" and dia > FIM - timedelta(days=120):
            media = 0
        if s["cenario"] == "descontinuado_com_estoque" and dia > FIM - timedelta(days=60):
            media = 0
        if _em_campanha(dia):
            media *= ALTA_DEMANDA_CAMPANHA
        procura = int(rng.poisson(media))
        vendido = min(procura, estoque + recebido)
        estoque = estoque + recebido - vendido
        if vendido > 0:
            desconto = 0.1 if _em_campanha(dia) else 0.0
            vendas.append((dia, vendido, round(vendido * s["preco"] * (1 - desconto), 2)))
        leituras.append((dia, estoque))

        # Política de compra: pede quando (estoque + pedidos a caminho) <= ponto de pedido.
        posicao = estoque + sum(p["unidades"] for p in pendentes)
        ponto = d * lead * 1.3 + 5
        pode = {
            "normal": True, "caixa": True,
            "ruptura": not (inicio_ruptura <= dia <= fim_ruptura),
            "parado": dia <= FIM - timedelta(days=125),
            "descontinuado_com_estoque": dia <= FIM - timedelta(days=80),
            "sem_vendas": False, "sem_compras": False,
        }[s["cenario"]]
        if pode and posicao <= ponto:
            pedir(dia, d * (lead + 14))
        # Compras forçadas: deixam estoque sobrando quando a demanda para.
        if s["cenario"] == "parado" and dia == FIM - timedelta(days=125):
            pedir(dia, d * 90)
        if s["cenario"] == "descontinuado_com_estoque" and dia == FIM - timedelta(days=80):
            pedir(dia, d * 90)
        if s["cenario"] == "sem_vendas" and dia == INICIO + timedelta(days=5):
            pedir(dia, s["moq"] * por_unidade)
    return vendas, leituras, pedidos


def _escrever(caminho: Path, cabecalho, linhas):
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cabecalho)
        w.writerows(linhas)


def gerar(pasta: Path = PASTA_PADRAO) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEMENTE)
    skus = _definir_skus(rng)

    linhas_vendas, linhas_estoque, linhas_compras = [], [], []
    for s in skus:
        vendas, leituras, pedidos = _simular(rng, s)
        linhas_vendas += [(s["sku"], d.isoformat(), u, f"{r:.2f}") for d, u, r in vendas]
        # Dias sem leitura: em alguns SKUs, ~6% dos dias não têm registro de estoque.
        falha = 0.06 if s["cenario"] in ("normal", "caixa", "ruptura") and int(s["sku"][-3:]) % 3 == 0 else 0
        linhas_estoque += [(s["sku"], d.isoformat(), e) for d, e in leituras
                           if d == INICIO or rng.random() >= falha]
        for p in pedidos:
            aberto = p["chegada"] > FIM
            linhas_compras.append((p["po_id"], s["fornecedor"], s["sku"], p["data_pedido"].isoformat(),
                                   "" if aberto else p["chegada"].isoformat(), p["quantidade"], p["unidade"]))

    # Defeitos de propósito: 8 vendas duplicadas (idênticas) e 5 leituras negativas.
    for i in rng.choice(len(linhas_vendas), size=8, replace=False):
        linhas_vendas.append(linhas_vendas[int(i)])
    for i in rng.choice(len(linhas_estoque), size=5, replace=False):
        sku, dia, _ = linhas_estoque[int(i)]
        linhas_estoque[int(i)] = (sku, dia, -int(rng.integers(1, 6)))
    linhas_vendas.sort(key=lambda l: (l[0], l[1]))
    linhas_estoque.sort(key=lambda l: (l[0], l[1]))

    _escrever(pasta / "skus.csv",
              ["sku", "marca", "descricao", "categoria", "status", "custo_unitario",
               "preco_venda", "fornecedor", "unidade_compra", "moq"],
              [(s["sku"], s["marca"], s["descricao"], s["categoria"], s["status"],
                f"{s['custo']:.2f}", f"{s['preco']:.2f}", s["fornecedor"],
                "cx 12 un" if s["caixa"] else "un", s["moq"]) for s in skus])
    _escrever(pasta / "vendas_diarias.csv", ["sku", "data", "unidades_vendidas", "receita"], linhas_vendas)
    _escrever(pasta / "estoque_diario.csv", ["sku", "data", "estoque_disponivel"], linhas_estoque)
    _escrever(pasta / "compras.csv",
              ["po_id", "fornecedor", "sku", "data_pedido", "data_recebimento", "quantidade", "unidade"],
              linhas_compras)
    _escrever(pasta / "fornecedores.csv", ["fornecedor", "nome_fornecedor"],
              [("F01", "Fornecedor Alfa"), ("F02", "Fornecedor Beta")])

    parametros = {
        "orcamento_90_dias": 250000,
        "custo_capital_ano": 0.12,
        "custo_armazenagem_mes": 0.01,
        "desconto_maximo": 0.30,
        "nivel_servico": {"A": 0.98, "B": 0.95, "C": 0.90},
        "limite_cobertura_dias": 120,
        "periodo_revisao_dias": 14,
        "campanhas": [{"nome": n, "inicio": i.replace(year=i.year + 1).isoformat(),
                       "fim": f.replace(year=f.year + 1).isoformat()} for n, i, f in CAMPANHAS],
    }
    (pasta / "parametros.json").write_text(json.dumps(parametros, indent=2, ensure_ascii=False) + "\n",
                                           encoding="utf-8")


def garantir_exemplo() -> None:
    """Gera os arquivos de exemplo se faltar algum. Os que já existem (todos) não são tocados."""
    nomes = [*(arquivo for arquivo, _ in ARQUIVOS.values()), "parametros.json"]
    if not all((PASTA_PADRAO / nome).exists() for nome in nomes):
        gerar()


if __name__ == "__main__":
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else PASTA_PADRAO
    gerar(destino)
    print(f"Dados fictícios gerados em {destino}")
