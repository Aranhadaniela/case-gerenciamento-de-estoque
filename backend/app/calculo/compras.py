"""Simulação de compras dia a dia, por SKU.

PREMISSA: a simulação supõe que TODAS as sugestões serão compradas. Ela mede a necessidade
total; o orçamento é aplicado depois (calculo/orcamento.py).

Índices de dia: 0 = D+1 (o dia seguinte à data de referência), 1 = D+2, ...
Na manhã do dia t:
    posição = estoque do fim de t-1 + tudo que ainda não chegou (inclusive o que chega em t)
    ponto de pedido do dia = previsão dos dias t .. t+L-1 + estoque de segurança
Se posição <= ponto de pedido do dia, sugere comprar:
    quantidade = previsão de t .. t+L+R-1 + estoque de segurança - posição,
                 arredondada para cima ao múltiplo do lote (em unidades)
O pedido é datado em t e chega em t+L (L = lead time arredondado para cima).
"""
import math

import numpy as np
import pandas as pd

from app.calculo.constantes import DIAS_PROJECAO_COMPRAS, UNIDADES_POR_CAIXA
from app.calculo.orcamento import aplicar_orcamento, resumir

EPS = 1e-9
REFORCO = "Reforço do estoque de segurança"
COLUNAS_SUGESTAO = [
    "sku", "fornecedor", "classe", "data_pedido", "chegada_prevista", "quantidade_unidades",
    "quantidade_unidade_compra", "unidade_compra", "valor", "unidades_protegidas", "margem_unitaria",
    "margem_protegida", "prioridade", "motivo", "ordem_no_sku", "posicao", "ponto_pedido_dia", "alertas",
    "data_estoque_acaba", "chega_depois_da_falta", "demanda_lead_time", "demanda_lead_time_revisao",
    "estoque_seguranca", "falta_antes_arredondar", "lote", "moq", "lead_dias", "campanhas", "caixa"]


def simular_sku(estoque_inicial: float, previsao: np.ndarray, lead: int, estoque_seguranca: float,
                revisao: int, lote: int, abertos: list[tuple[int, int]],
                dias_decisao: int = DIAS_PROJECAO_COMPRAS, registrar_trilha: bool = False):
    """Simula um SKU. `previsao[i]` é a demanda prevista do dia i (precisa ter pelo menos
    dias_decisao + lead + revisao posições). `abertos` é [(dia de chegada, quantidade)].

    Devolve (sugestões, trilha). Cada sugestão é um dict com t, chegada, quantidade, posicao,
    ponto_pedido, protegidas e acaba (dia em que o estoque acaba antes da chegada, ou None)."""
    horizonte = len(previsao)
    acumulada = np.concatenate(([0.0], np.cumsum(previsao)))

    def demanda(de: int, ate: int) -> float:  # soma dos dias de .. ate-1
        return float(acumulada[min(ate, horizonte)] - acumulada[min(de, horizonte)])

    chegadas = np.zeros(horizonte + 1)
    for dia, quantidade in abertos:
        chegadas[min(dia, horizonte)] += quantidade

    estoque = float(estoque_inicial)  # estoque do fim do dia anterior (nunca negativo)
    anteriores = 0
    sugestoes, trilha = [], []
    for t in range(dias_decisao):
        posicao = estoque + chegadas[t:].sum()
        ponto = demanda(t, t + lead) + estoque_seguranca
        pedido = 0
        if posicao <= ponto + EPS:
            falta = demanda(t, t + lead + revisao) + estoque_seguranca - posicao
            if falta > EPS:
                pedido = max(lote, math.ceil(falta / lote - EPS) * lote)
                chegada = t + lead
                protegidas = demanda(0, chegada + revisao) - estoque_inicial - anteriores
                protegidas -= sum(q for d, q in abertos if d <= chegada + revisao - 1)
                protegidas = min(max(protegidas, 0.0), float(pedido))
                acaba, depois = dia_em_que_o_estoque_acaba(
                    estoque_inicial, previsao, chegadas, chegada, dias_decisao)
                sugestoes.append({"t": t, "chegada": chegada, "quantidade": int(pedido), "posicao": float(posicao),
                                  "ponto_pedido": float(ponto), "protegidas": protegidas,
                                  "acaba": acaba, "chega_depois": depois,
                                  "demanda_lead_time": demanda(t, t + lead),
                                  "demanda_lead_time_revisao": demanda(t, t + lead + revisao),
                                  "falta": float(falta), "lote": int(lote)})
                chegadas[chegada] += pedido  # só depois de olhar o estoque SEM esta compra
                anteriores += pedido
        chegou = chegadas[t]
        estoque = max(estoque + chegou - previsao[t], 0.0)
        if registrar_trilha:
            trilha.append({"dia": t, "previsao": float(previsao[t]), "posicao_manha": float(posicao),
                           "ponto_pedido": float(ponto), "pedido": int(pedido), "chegou": float(chegou),
                           "estoque_fim": estoque})
    return sugestoes, trilha


def dia_em_que_o_estoque_acaba(estoque_inicial: float, previsao: np.ndarray, chegadas: np.ndarray,
                               chegada: int, dias_decisao: int = DIAS_PROJECAO_COMPRAS):
    """Só informação: quando o estoque projetado zera, SEM contar a sugestão que chega em `chegada`.

    `chegadas` tem só os pedidos em aberto e as sugestões ANTERIORES do mesmo SKU (nunca a própria
    sugestão nem as seguintes). O saldo é projetado desde o dia 0.
    Devolve (dia, chega_depois_da_falta):
      - saldo zerado no fim da véspera da chegada -> (primeiro dia dessa sequência sem estoque, True)
      - senão -> (primeiro dia sem estoque a partir da chegada dentro do horizonte, ou None, False)
    Uma falta antiga, já resolvida por uma chegada anterior, não conta."""
    ultimo = max(dias_decisao, chegada)  # se a chegada passa do horizonte, projeta até a chegada
    saldos = []
    saldo = float(estoque_inicial)
    for k in range(ultimo):
        saldo = max(saldo + chegadas[k] - previsao[k], 0.0)
        saldos.append(saldo)
    zerado = saldos[chegada - 1] <= EPS if chegada >= 1 else float(estoque_inicial) <= EPS
    if zerado:
        k = chegada - 1
        while k >= 1 and saldos[k - 1] <= EPS:
            k -= 1
        return max(k, 0), True
    for k in range(chegada, dias_decisao):
        if saldos[k] <= EPS:
            return k, False
    return None, False


GRUPO_AGORA, GRUPO_PROXIMAS, GRUPO_FORA = "agora", "proximas", "fora_do_orcamento"


def classificar_grupo(situacao: str, data_pedido: pd.Timestamp, primeiro_dia: pd.Timestamp) -> str:
    """Cada sugestão em um só grupo: fora do orçamento; dentro e pedir já no primeiro dia (agora);
    dentro e pedir depois (próximas)."""
    if situacao != "dentro_do_orcamento":
        return GRUPO_FORA
    return GRUPO_AGORA if data_pedido == primeiro_dia else GRUPO_PROXIMAS


def _data(data_ref: pd.Timestamp, dia: int) -> pd.Timestamp:
    return data_ref + pd.Timedelta(days=dia + 1)


def separar_avaliados(parametros_sku: pd.DataFrame, skus: pd.DataFrame, estoque_atual: pd.Series):
    """Quais SKUs entram nas compras (e no simulador): ativos com demanda, lead time e leitura de
    estoque conhecidos. Devolve (base indexada por sku, avaliados, nao_avaliados)."""
    base = parametros_sku.merge(skus[["sku", "custo_unitario", "preco_venda", "moq", "unidade_compra"]], on="sku")
    base["caixa"] = base["unidade_compra"] == "cx 12 un"
    base["lote"] = base["moq"] * base["caixa"].map({True: UNIDADES_POR_CAIXA, False: 1})
    base["lead_dias"] = np.ceil(base["lead_time"])  # NaN continua NaN
    base = base.set_index("sku", drop=False)

    ativos = base[base["status"] == "ativo"]
    motivos = {}
    for sku, r in ativos.iterrows():
        faltas = []
        if r["sem_dados_demanda"] or pd.isna(r["demanda_diaria"]):
            faltas.append("sem demanda conhecida")
        if pd.isna(r["lead_time"]):
            faltas.append("sem lead time")
        if sku not in estoque_atual.index:
            faltas.append("sem leitura de estoque")
        if faltas:
            motivos[sku] = ", ".join(faltas)
    avaliados = ativos[~ativos["sku"].isin(motivos)]
    nao_avaliados = pd.DataFrame({"sku": list(motivos), "motivo": list(motivos.values())},
                                 columns=["sku", "motivo"])
    return base, avaliados, nao_avaliados


def planejar_compras(parametros_sku: pd.DataFrame, skus: pd.DataFrame, estoque_atual: pd.Series,
                     abertos: pd.DataFrame, fatores: list[dict], data_ref: pd.Timestamp, orcamento: float,
                     revisao_dias: int, limite_cobertura_dias: float, trilha_skus=(),
                     dias_decisao: int = DIAS_PROJECAO_COMPRAS) -> dict:
    """Orquestra a simulação de todos os SKUs e aplica o orçamento.

    `parametros_sku`: tabela da etapa 2. `skus`: custo_unitario, preco_venda, moq, unidade_compra.
    `estoque_atual`: saldo na data de referência, por sku. `abertos`: compras sem recebimento
    (po_id, sku, quantidade, data_pedido). `fatores`: saída de calcular_fatores.
    """
    base, avaliados, nao_avaliados = separar_avaliados(parametros_sku, skus, estoque_atual)

    # Previsão de cada dia = demanda × fator da campanha (um só fator por campanha, todos os SKUs).
    lead_max = int(avaliados["lead_dias"].max()) if len(avaliados) else 0
    horizonte = dias_decisao + lead_max + revisao_dias + 1
    datas = pd.date_range(data_ref + pd.Timedelta(days=1), periods=horizonte)
    fator_dia, campanha_dia = np.ones(horizonte), np.array([""] * horizonte, dtype=object)
    for f in fatores:
        no_dia = np.asarray((datas >= f["inicio"]) & (datas <= f["fim"]))
        mais_forte = no_dia & (f["fator"] > fator_dia)
        fator_dia = np.where(mais_forte, f["fator"], fator_dia)
        campanha_dia = np.where(no_dia & (campanha_dia == ""), f["nome"], campanha_dia)

    # Pedidos em aberto: chegam em data_pedido + lead time; se já passou, no primeiro dia (atrasado).
    abertos = abertos.merge(base[["lead_dias", "custo_unitario"]], left_on="sku", right_index=True, how="left")
    conhecido = abertos["lead_dias"].notna()
    chegada_prevista = abertos["data_pedido"] + pd.to_timedelta(abertos["lead_dias"].fillna(0), unit="D")
    abertos["dia_chegada"] = ((chegada_prevista - data_ref).dt.days - 1).clip(lower=0)
    abertos["atrasado"] = conhecido & (((chegada_prevista - data_ref).dt.days - 1) < 0)
    abertos_resumo = {"pedidos": int(len(abertos)), "unidades": int(abertos["quantidade"].sum()),
                      "valor": float((abertos["quantidade"] * abertos["custo_unitario"]).sum()),
                      "atrasados": int(abertos["atrasado"].sum())}

    alertas, linhas, trilhas = [], [], {}
    for sku, r in avaliados.iterrows():
        lead = int(r["lead_dias"])
        previsao = r["demanda_diaria"] * fator_dia
        do_sku = abertos[(abertos["sku"] == sku) & conhecido]
        lista_abertos = [(int(d), int(q)) for d, q in zip(do_sku["dia_chegada"], do_sku["quantidade"])]
        for _, a in do_sku[do_sku["atrasado"]].iterrows():
            alertas.append({"tipo": "pedido_em_aberto_atrasado", "sku": sku,
                            "mensagem": f"Pedido {a['po_id']} já deveria ter chegado; considerado no primeiro dia do período."})
        sugestoes, trilha = simular_sku(
            estoque_atual[sku], previsao, lead, float(r["estoque_seguranca"]), revisao_dias, int(r["lote"]),
            lista_abertos, dias_decisao, registrar_trilha=sku in trilha_skus)
        if sku in trilha_skus:
            tr = pd.DataFrame(trilha)
            tr["data"] = [_data(data_ref, int(d)) for d in tr["dia"]]
            trilhas[sku] = tr

        margem = float(r["preco_venda"] - r["custo_unitario"])
        lote_cobre_demais = r["demanda_diaria"] > 0 and r["lote"] / r["demanda_diaria"] > limite_cobertura_dias
        for ordem, s in enumerate(sugestoes, start=1):
            valor = s["quantidade"] * float(r["custo_unitario"])
            protegidas = s["protegidas"]
            margem_protegida = protegidas * margem
            cod = []
            if lote_cobre_demais:
                cod.append("lote_minimo_acima_da_cobertura")
                alertas.append({"tipo": "lote_minimo_acima_da_cobertura", "sku": sku, "mensagem":
                                f"O lote mínimo ({int(r['lote'])} un) cobre {r['lote'] / r['demanda_diaria']:.0f} dias, "
                                f"acima do limite de {limite_cobertura_dias:g}."})
            if s["chega_depois"]:
                cod.append("chegada_apos_fim_do_estoque")
                alertas.append({"tipo": "chegada_apos_fim_do_estoque", "sku": sku, "mensagem":
                                f"Chegada em {_data(data_ref, s['chegada']):%Y-%m-%d}, mas o estoque projetado acaba "
                                f"em {_data(data_ref, s['acaba']):%Y-%m-%d}."})
            if margem <= 0:
                cod.append("margem_negativa_ou_zero")
                alertas.append({"tipo": "margem_negativa_ou_zero", "sku": sku,
                                "mensagem": "Preço de venda menor ou igual ao custo: a compra fica fora do orçamento."})
            if r["pouco_historico"]:
                cod.append("pouco_historico")
            nomes = sorted({n for n in campanha_dia[s["t"]:s["t"] + lead + revisao_dias] if n})
            campanha = f"; inclui a campanha {', '.join(nomes)}" if nomes else ""
            if protegidas <= EPS:
                motivo = (f"{REFORCO}: posição de {s['posicao']:.0f} un no ponto de pedido de "
                          f"{s['ponto_pedido']:.0f} un, com a demanda já coberta{campanha}.")
            else:
                motivo = (f"Posição de {s['posicao']:.0f} un chegou ao ponto de pedido de {s['ponto_pedido']:.0f} un; "
                          f"cobre {lead} dias de lead time e {revisao_dias} de revisão{campanha}.")
            unidade = s["quantidade"] // UNIDADES_POR_CAIXA if r["caixa"] else s["quantidade"]
            linhas.append({
                "sku": sku, "fornecedor": r["fornecedor"], "classe": r["classe"],
                "data_pedido": _data(data_ref, s["t"]), "chegada_prevista": _data(data_ref, s["chegada"]),
                "quantidade_unidades": s["quantidade"], "quantidade_unidade_compra": int(unidade),
                "unidade_compra": r["unidade_compra"], "valor": valor, "unidades_protegidas": protegidas,
                "margem_unitaria": margem, "margem_protegida": margem_protegida,
                "prioridade": margem_protegida / valor, "motivo": motivo, "ordem_no_sku": ordem,
                "posicao": s["posicao"], "ponto_pedido_dia": s["ponto_pedido"], "alertas": cod,
                "data_estoque_acaba": None if s["acaba"] is None else _data(data_ref, s["acaba"]),
                "chega_depois_da_falta": bool(s["chega_depois"]),
                "demanda_lead_time": s["demanda_lead_time"],
                "demanda_lead_time_revisao": s["demanda_lead_time_revisao"],
                "estoque_seguranca": float(r["estoque_seguranca"]), "falta_antes_arredondar": s["falta"],
                "lote": s["lote"], "moq": int(r["moq"]), "lead_dias": lead,
                "campanhas": nomes, "caixa": bool(r["caixa"])})

    sugestoes = pd.DataFrame(linhas, columns=COLUNAS_SUGESTAO)
    sugestoes = aplicar_orcamento(sugestoes, orcamento)
    for f in fatores:
        if f["sem_historico"]:
            alertas.append({"tipo": "campanha_sem_historico", "sku": None, "mensagem":
                            f"Campanha '{f['nome']}': sem histórico suficiente no ano anterior; fator 1."})
    return {
        "sugestoes": sugestoes, "nao_avaliados": nao_avaliados, "alertas": alertas, "trilhas": trilhas,
        "totais": resumir(sugestoes, orcamento, abertos_resumo),
        "fatores_campanha": fatores,
        "descontinuados_ignorados": int((base["status"] == "descontinuado").sum()),
        "skus_avaliados": int(len(avaliados)),
    }


def resumir_grupos(sugestoes: pd.DataFrame) -> dict:
    """Quantidade e valor de cada grupo (agora, próximas, fora do orçamento) e o valor usado do
    orçamento (agora + próximas). Serve para o total geral e para o total filtrado."""
    grupos = {}
    for g in (GRUPO_AGORA, GRUPO_PROXIMAS, GRUPO_FORA):
        parte = sugestoes[sugestoes["grupo"] == g]
        grupos[g] = {"sugestoes": int(len(parte)), "valor": float(parte["valor"].sum()),
                     "unidades": int(parte["quantidade_unidades"].sum())}
    usado = grupos[GRUPO_AGORA]["valor"] + grupos[GRUPO_PROXIMAS]["valor"]
    return {"grupos": grupos, "valor_usado": float(usado),
            "necessidade_total": float(sugestoes["valor"].sum()),
            "margem_protegida": float(sugestoes.loc[sugestoes["grupo"] != GRUPO_FORA, "margem_protegida"].sum()),
            "margem_em_risco": float(sugestoes.loc[sugestoes["grupo"] == GRUPO_FORA, "margem_protegida"].sum()),
            "sugestoes": int(len(sugestoes))}
