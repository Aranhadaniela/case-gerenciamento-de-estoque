"""Serviço do simulador de nível de serviço. Não grava nada: os cenários são calculados na hora
e os parâmetros do banco não mudam."""
import pandas as pd
from sqlalchemy.orm import Session

from app.calculo.compras import separar_avaliados
from app.calculo import constantes as k
from app.calculo.constantes import NIVEL_REFERENCIA, NIVEIS_CENARIO
from app.calculo.parametros_estoque import aplicar_niveis_de_servico
from app.calculo.simulador import (comparar_cenarios, frase_neutra, nome_do_nivel, resumir_cenario,
                                   simular_cenario, validar_nivel)
from app.esquemas.parametros import Parametros
from app.servicos import compras as servico_compras
from app.servicos.entradas import Escopo, carregar_entradas

PREMISSAS = [
    "Demanda e atrasos seguem a distribuição normal.",
    "O resultado anual usa a demanda sem campanhas.",
    "O capital mostrado é só o do estoque de segurança, não o estoque total.",
    "A margem perdida é uma estimativa para comparar cenários, não uma previsão.",
    "Cada período de revisão conta como um ciclo exposto ao risco do lead time.",
]
AVISO_MEDIDAS = ("'Dentro do orçamento' cobre só os 90 dias de compras; a margem e o custo anuais são uma "
                 "estimativa por ano. Medem coisas diferentes: não some uma com a outra.")


def _id_uniforme(nivel: float) -> str:
    return f"uniforme_{nivel:g}"


def simular_de_tabelas(tabelas: dict[str, pd.DataFrame], parametros: Parametros,
                       nivel_extra: float | None = None) -> dict:
    """Roda os cenários (90%, 95%, 98%, 99%, por classe e, se pedido, `nivel_extra` em fração)
    e compara. Levanta NivelDeServicoInvalido se o nível extra estiver fora de 50% a 99,9%."""
    if nivel_extra is not None:
        validar_nivel(nivel_extra)
    contexto = servico_compras.preparar_compras(tabelas, parametros)

    por_classe = parametros.nivel_servico.model_dump()
    cenarios = [(_id_uniforme(n), nome_do_nivel(n) + " para todos", dict.fromkeys("ABC", n)) for n in NIVEIS_CENARIO]
    nomes_por_classe = ", ".join(f"{c} {nome_do_nivel(n)}" for c, n in por_classe.items())
    cenarios.append(("por_classe", f"Por classe ({nomes_por_classe})", por_classe))
    avisos = [AVISO_MEDIDAS]
    if nivel_extra is not None:
        if any(abs(nivel_extra - n) < 1e-9 for n in NIVEIS_CENARIO):
            avisos.append(f"O nível {nome_do_nivel(nivel_extra)} já é um dos cenários padrão.")
        else:
            cenarios.append((_id_uniforme(nivel_extra), nome_do_nivel(nivel_extra) + " para todos (informado)",
                             dict.fromkeys("ABC", nivel_extra)))

    resultados, por_sku, compras_cenario = [], {}, {}
    avaliados = None
    for id_, nome, niveis in cenarios:
        compras = servico_compras.compras_do_cenario(contexto, parametros, niveis)
        if avaliados is None:  # os mesmos SKUs da etapa 4, iguais em todos os cenários
            _, avaliados, _ = separar_avaliados(compras["parametros_sku"], contexto["skus"], contexto["estoque_atual"])
        sim = simular_cenario(avaliados, niveis, parametros.custo_capital_ano, parametros.custo_armazenagem_mes,
                              parametros.periodo_revisao_dias)
        por_sku[id_] = sim
        t = compras["totais"]
        compras_cenario[id_] = {k: t[k] for k in ("necessidade_total", "dentro_do_orcamento", "fora_do_orcamento",
                                                  "saldo", "sugestoes", "sugestoes_dentro", "orcamento")}
        resultados.append({"id": id_, "nome": nome, "niveis": niveis, "resumo": resumir_cenario(sim)})

    id_ref = _id_uniforme(NIVEL_REFERENCIA)
    comparacao = comparar_cenarios(resultados, id_ref)
    for c in comparacao:
        c["compras_90_dias"] = compras_cenario[c["id"]]
    return {
        "data_referencia": contexto["data_ref"], "skus_avaliados": int(len(avaliados)), "referencia": id_ref,
        "parametros": {"custo_capital_ano": parametros.custo_capital_ano,
                       "custo_armazenagem_mes": parametros.custo_armazenagem_mes,
                       "periodo_revisao_dias": parametros.periodo_revisao_dias,
                       "orcamento_90_dias": parametros.orcamento_90_dias},
        "cenarios": comparacao, "por_sku": por_sku, "frase": frase_neutra(comparacao, id_ref),
        "avisos": avisos, "premissas": PREMISSAS,
    }


def simular(sessao: Session, escopo: Escopo, nivel_extra: float | None = None) -> dict:
    return simular_de_tabelas(*carregar_entradas(sessao, escopo), nivel_extra=nivel_extra)


# ---------------------------------------------------------------- formato da API (dados, não textos)
CODIGOS_PREMISSAS = ["distribuicao_normal", "resultado_anual_sem_campanhas", "capital_so_estoque_de_seguranca",
                     "margem_perdida_e_estimativa", "ciclo_por_periodo_de_revisao"]
ID_EM_USO = "por_classe"
OBSERVACAO = ("Estimativa para comparar cenários, não uma previsão. 'Dentro do orçamento' (90 dias de compras) e a "
              "margem perdida anual medem coisas diferentes: não some uma com a outra. A margem perdida em 90 dias "
              "é o valor anual x 90 / 365.")


def _metricas(m: dict, em_uso: dict) -> dict:
    por_90 = m["margem_perdida_ano"] * 90 / k.DIAS_POR_ANO
    ref_90 = em_uso["margem_perdida_ano"] * 90 / k.DIAS_POR_ANO
    return m | {"margem_perdida_90d": por_90,
                "diferenca_vs_em_uso": {"capital": m["capital"] - em_uso["capital"],
                                        "margem_perdida_90d": por_90 - ref_90}}


def para_api(resultado: dict, parametros: Parametros, nivel_extra: float | None = None) -> dict:
    """Converte o resultado do simulador no formato da API: tipos fechados, avisos com código,
    `em_uso` no cenário por classe e as diferenças em relação a ele."""
    cenarios = resultado["cenarios"]
    em_uso = next(c for c in cenarios if c["id"] == ID_EM_USO)
    saida = []
    for c in cenarios:
        if c["id"] == ID_EM_USO:
            tipo = "por_classe"
        elif nivel_extra is not None and c["id"] == _id_uniforme(nivel_extra) and not any(
                abs(nivel_extra - n) < 1e-9 for n in NIVEIS_CENARIO):
            tipo = "informado"
        else:
            tipo = "uniforme"
        saida.append({
            "id": c["id"], "tipo": tipo, "niveis": c["niveis"], "em_uso": c["id"] == ID_EM_USO,
            "total": _metricas(c["total"], em_uso["total"]),
            "por_classe": {cl: _metricas(v, em_uso["por_classe"][cl]) for cl, v in c["por_classe"].items()},
            "compras_90_dias": c["compras_90_dias"]})
    melhor = max(cenarios, key=lambda c: c["total"]["ganho_liquido"])
    avisos = [{"codigo": "medidas_diferentes" if a == AVISO_MEDIDAS else "nivel_ja_e_cenario_padrao", "mensagem": a}
              for a in resultado["avisos"]]
    premissas = [{"codigo": cod, "mensagem": texto} for cod, texto in zip(CODIGOS_PREMISSAS, resultado["premissas"])]
    return {
        "data_referencia": resultado["data_referencia"], "skus_avaliados": resultado["skus_avaliados"],
        "referencia": resultado["referencia"], "em_uso": ID_EM_USO, "parametros": resultado["parametros"],
        "cenarios": saida,
        "maior_ganho_liquido": {"id": melhor["id"], "ganho_liquido": melhor["total"]["ganho_liquido"],
                                "capital": melhor["total"]["capital"]},
        "avisos": avisos, "premissas": premissas, "observacao": OBSERVACAO}


def simular_para_api(sessao: Session, escopo: Escopo, nivel_extra: float | None = None) -> dict:
    tabelas, parametros = carregar_entradas(sessao, escopo)
    return para_api(simular_de_tabelas(tabelas, parametros, nivel_extra), parametros, nivel_extra)
