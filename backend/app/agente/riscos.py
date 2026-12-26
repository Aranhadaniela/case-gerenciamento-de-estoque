"""Fatos que o CÓDIGO escreve: riscos de cada compra, aviso sobre o orçamento e comparação entre cenários.
O agente só escolhe os riscos pelo código. Funções puras, com números que já são calculados."""
import pandas as pd

from app.calculo.simulador import nome_do_nivel, reais

# Limites dos dois riscos que pedem um corte.
FOLGA_CURTA_DIAS = 3  # sem esta compra, o estoque acabaria até tantos dias depois da chegada
VARIACAO_ALTA_DO_PRAZO = 0.30  # desvio do prazo de entrega dividido pelo prazo médio


def _data(x) -> str:
    return f"{pd.Timestamp(x):%d/%m/%Y}"


def _dias(n: int) -> str:
    return f"{n} dia" if n == 1 else f"{n} dias"


def riscos_da_compra(item: dict, prazo_medio, desvio_prazo, fornecedor_atrasado: bool) -> list[dict]:
    """`item` é o do Contexto e precisa poder entrar em um pedido. Vale a chegada de quem pede agora
    (antecipada, se for o caso)."""
    a, acaba = item["antecipacao"], item["data_estoque_acaba"]
    chegada = a["nova_chegada"]
    achados = []
    if a["chega_depois_da_falta"]:
        achados.append(("chega_depois_da_falta", f"Chega em {_data(chegada)}, depois de o estoque acabar "
                                                 f"(previsto para {_data(acaba)})."))
    elif acaba is not None and (acaba - chegada).days <= FOLGA_CURTA_DIAS:
        folga = (acaba - chegada).days
        quando = "no mesmo dia" if folga == 0 else f"só {_dias(folga)} depois"
        achados.append(("pouca_folga_na_chegada", f"Folga curta: chega em {_data(chegada)} e, sem esta compra, "
                                                  f"o estoque acabaria {quando}, em {_data(acaba)}."))
    if prazo_medio and pd.notna(desvio_prazo) and desvio_prazo / prazo_medio >= VARIACAO_ALTA_DO_PRAZO:
        achados.append(("prazo_varia_muito", f"O prazo de entrega varia muito: média de {_dias(round(prazo_medio))}, "
                                             f"com variação de {_dias(round(desvio_prazo))}."))
    if fornecedor_atrasado:
        achados.append(("fornecedor_com_atraso", f"O fornecedor {item['fornecedor']} tem pedido já feito que passou "
                                                 "da data prevista de chegada."))
    if item["ordem"] > 1:
        achados.append(("depende_da_compra_anterior", "Depende de a compra anterior deste produto ser feita."))
    if "lote_minimo_acima_da_cobertura" in item["alertas"]:
        achados.append(("lote_minimo_alto", "O mínimo de compra é muito para o quanto o produto vende."))
    if "pouco_historico" in item["alertas"]:
        achados.append(("pouco_historico", "Pouco histórico de vendas: a previsão é menos confiável."))
    return [{"codigo": c, "texto": t} for c, t in achados]


def frase_do_orcamento(motivos: dict) -> str | None:
    """`motivos`: contagem por código, das compras que ficaram fora."""
    total = sum(motivos.values())
    if not total:
        return None
    nomes = {"nao_cabe_no_saldo": ("não cabe no saldo", "não cabem no saldo"),
             "depende_da_compra_anterior": ("depende de uma compra anterior que ficou fora",
                                            "dependem de uma compra anterior que ficou fora"),
             "margem_negativa_ou_zero": ("tem margem zero ou negativa", "têm margem zero ou negativa")}
    partes = [f"{n} {nomes[m][n > 1]}" for m, n in motivos.items() if n]
    frase = (f"{total} {'compra ficou' if total == 1 else 'compras ficaram'} fora do orçamento: "
             f"{', '.join(partes)}. Os produtos dessas compras podem faltar.")
    if motivos.get("margem_negativa_ou_zero"):
        frase += " Aumentar o orçamento não resolve as de margem zero ou negativa."
    return frase


def nome_dos_niveis(n: dict) -> str:
    if len(set(n.values())) == 1:
        return f"{nome_do_nivel(n['A'])} para todos"
    return "por classe: " + ", ".join(f"{c} {nome_do_nivel(v)}" for c, v in n.items())


def frase_do_nivel(em_uso: dict, escolhido: dict) -> str:
    """No lugar de uma justificativa que contradiz a escolha: só o que foi calculado. `em_uso`: os níveis;
    `escolhido`: o cenário como o Simulador o devolve."""
    total = escolhido["total"]
    if escolhido["em_uso"]:
        return (f"A escolha foi manter o nível em uso, {nome_dos_niveis(em_uso)}. Capital no estoque de segurança: "
                f"{reais(total['capital'])}. Margem perdida estimada por ano: {reais(total['margem_perdida_ano'])}.")
    diferenca = total["diferenca_vs_em_uso"]

    def quanto(valor: float) -> str:
        return "não muda" if round(valor, 2) == 0 else f"muda {reais(abs(valor))} a {'mais' if valor > 0 else 'menos'}"
    return (f"A escolha foi trocar {nome_dos_niveis(em_uso)} por {nome_dos_niveis(escolhido['niveis'])}. Em relação "
            f"ao nível em uso, o capital no estoque de segurança {quanto(diferenca['capital'])} e a margem perdida "
            f"estimada em 90 dias {quanto(diferenca['margem_perdida_90d'])}.")


def comparacao_de_cenarios(escolhido: dict, indicado: dict) -> list[str]:
    """Escolha do agente menos a do Simulador. Entradas: cenários como o Simulador os devolve."""
    linhas = [f"Comparação da escolha do agente ({nome_dos_niveis(escolhido['niveis'])}) com o Simulador "
              f"({nome_dos_niveis(indicado['niveis'])}):"]
    for chave, nome in (("capital", "Capital parado no estoque de segurança (enquanto o nível valer)"),
                        ("margem_perdida_90d", "Margem perdida estimada em 90 dias"),
                        ("ganho_liquido", "Ganho líquido estimado por ano, em relação a 90% para todos")):
        d = round(escolhido["total"][chave] - indicado["total"][chave], 2)
        linhas.append(f"{nome}: " + ("sem diferença." if d == 0 else
                                     f"{reais(abs(d))} a {'mais' if d > 0 else 'menos'}."))
    return linhas
