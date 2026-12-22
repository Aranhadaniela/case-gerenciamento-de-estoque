"""Demanda diária e desvio na janela recente.

Dia VÁLIDO = dia da janela que não é: ruptura, ajustado, campanha nem sem leitura de estoque.
Dias válidos sem venda contam como zero.
"""
import pandas as pd

from app.calculo.constantes import JANELA_DEMANDA_DIAS, MIN_DIAS_VALIDOS_DEMANDA


def intervalos_de_campanha(campanhas: list[tuple]) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Para cada campanha cadastrada (futura), devolve as próprias datas E as mesmas datas
    um ano antes (onde está o efeito da campanha no histórico)."""
    intervalos = []
    for inicio, fim in campanhas:
        inicio, fim = pd.Timestamp(inicio), pd.Timestamp(fim)
        intervalos.append((inicio, fim))
        intervalos.append((inicio - pd.DateOffset(years=1), fim - pd.DateOffset(years=1)))
    return intervalos


def montar_grade(skus: list[str], vendas: pd.DataFrame, estoque: pd.DataFrame,
                 campanhas: list[tuple], data_inicio: pd.Timestamp, data_fim: pd.Timestamp) -> pd.DataFrame:
    """Uma linha por SKU e por dia, de data_inicio a data_fim, com as marcas de exclusão
    (sem_leitura, ajustado, ruptura, campanha) e a coluna `valido`."""
    dias = pd.date_range(data_inicio, data_fim)
    grade = pd.MultiIndex.from_product([skus, dias], names=["sku", "data"]).to_frame(index=False)
    vendidas = vendas.groupby(["sku", "data"], as_index=False)["unidades_vendidas"].sum()
    grade = grade.merge(vendidas, on=["sku", "data"], how="left")
    grade = grade.merge(estoque[["sku", "data", "estoque_disponivel", "origem"]],
                        on=["sku", "data"], how="left")

    grade["unidades_vendidas"] = grade["unidades_vendidas"].fillna(0)
    grade["sem_leitura"] = grade["estoque_disponivel"].isna()  # antes da primeira leitura
    grade["ajustado"] = grade["origem"] == "ajustado"          # conta deu negativo: dado inconsistente
    grade["ruptura"] = (grade["estoque_disponivel"] == 0) & ~grade["ajustado"]
    grade["campanha"] = False
    for inicio, fim in intervalos_de_campanha(campanhas):
        grade["campanha"] |= (grade["data"] >= inicio) & (grade["data"] <= fim)
    grade["valido"] = ~(grade["sem_leitura"] | grade["ajustado"] | grade["ruptura"] | grade["campanha"])
    return grade


def montar_janela(skus: list[str], vendas: pd.DataFrame, estoque: pd.DataFrame,
                  campanhas: list[tuple], data_ref: pd.Timestamp,
                  dias_janela: int = JANELA_DEMANDA_DIAS) -> pd.DataFrame:
    """A grade dos últimos `dias_janela` dias, terminando na data de referência."""
    inicio = data_ref - pd.Timedelta(days=dias_janela - 1)
    return montar_grade(skus, vendas, estoque, campanhas, inicio, data_ref)


def calcular_demanda(janela: pd.DataFrame,
                     minimo_dias_validos: int = MIN_DIAS_VALIDOS_DEMANDA) -> pd.DataFrame:
    """Uma linha por SKU: demanda diária (média) e desvio amostral (n-1).

    - 0 dias válidos: demanda e desvio VAZIOS (NaN) e `sem_dados_demanda`. Não é demanda zero:
      um item em ruptura a janela inteira tem demanda desconhecida.
    - 1 dia válido: desvio 0 (não há variação para medir).
    - dias válidos sem nenhuma venda: demanda 0 (aqui sim sabemos que foi zero).
    """
    todos = janela["sku"].drop_duplicates()
    validos = janela[janela["valido"]].groupby("sku")["unidades_vendidas"]
    resumo = pd.DataFrame({
        "dias_validos": validos.size(),
        "demanda_diaria": validos.mean(),
        "desvio_demanda": validos.std(ddof=1),
    }).reindex(todos)

    resumo["dias_validos"] = resumo["dias_validos"].fillna(0).astype(int)
    resumo.loc[resumo["dias_validos"] == 1, "desvio_demanda"] = 0.0

    excluidos = janela.groupby("sku")[["ruptura", "ajustado", "campanha", "sem_leitura"]].sum().astype(int)
    excluidos.columns = ["dias_ruptura", "dias_ajustados", "dias_campanha", "dias_sem_leitura"]
    resumo = resumo.join(excluidos)

    resumo["pouco_historico"] = (resumo["dias_validos"] > 0) & (resumo["dias_validos"] < minimo_dias_validos)
    resumo["sem_dados_demanda"] = resumo["dias_validos"] == 0
    return resumo.rename_axis("sku").reset_index()
