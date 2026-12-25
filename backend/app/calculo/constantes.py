"""Constantes do cálculo, todas num lugar só. Mude aqui, não espalhado pelo código."""
from datetime import date


JANELA_DEMANDA_DIAS = 90          # dias do calendário usados na demanda (termina na data de referência)
JANELA_ABC_DIAS = 180             # dias de receita usados na classe ABC
MIN_PEDIDOS_LEAD_TIME_SKU = 5     # pedidos recebidos para confiar no lead time do próprio SKU
MIN_DIAS_VALIDOS_DEMANDA = 30     # abaixo disso a demanda é marcada como "pouco histórico"

CORTE_ABC_A = 0.80                # classe A: receita acumulada ANTES do SKU abaixo de 80%
CORTE_ABC_B = 0.95                # classe B: abaixo de 95%; o resto é C

# --- Etapa 3: venda perdida e estoque parado ---
JANELA_VENDA_PERDIDA_DIAS = 28            # dias para cada lado do dia de ruptura (estimativa local)
MIN_DIAS_VALIDOS_VENDA_PERDIDA = 7        # abaixo disso a estimativa do dia fica vazia
RECENTE_VENDA_PERDIDA_DIAS = 90           # "últimos 90 dias" do resumo de venda perdida
DIAS_SEM_VENDA_PARADO = 90                # sem venda há N dias ou mais (com estoque) = parado
DIAS_ITEM_NOVO = 90                       # primeira leitura de estoque há menos de N dias = "item novo"

# --- Etapa 4: compras em 90 dias e orçamento ---
UNIDADES_POR_CAIXA = 12                   # "cx 12 un"
DIAS_PROJECAO_COMPRAS = 90                # dias em que se decidem compras (começa em D+1)
DIAS_VALIDOS_FATOR_CAMPANHA = 28          # dias normais antes da campanha, por SKU, para o fator
MIN_DIAS_CAMPANHA_SEM_RUPTURA = 7         # dias da campanha sem ruptura, por SKU, para o fator
FATOR_CAMPANHA_MINIMO = 1.0               # campanha nunca reduz a demanda prevista

# --- Etapa 5: simulador de nível de serviço ---
NIVEIS_CENARIO = (0.90, 0.95, 0.98, 0.99)  # cenários para todos os SKUs
NIVEL_REFERENCIA = 0.90                    # base de comparação (margem protegida e custo extra)
NIVEL_MINIMO = 0.50
NIVEL_MAXIMO = 0.999
DIAS_POR_ANO = 365

# Limites de entrada: o que passa daqui não cabe no banco ou faz o cálculo consumir memória demais.
MAX_INTEIRO = 2_147_483_647          # INTEGER do PostgreSQL
MIN_DINHEIRO = 0.0001                # menor valor que Numeric(14, 4) guarda sem virar zero
MAX_DINHEIRO = 9_999_999_999.9999    # maior valor de Numeric(14, 4)
DATA_MINIMA, DATA_MAXIMA = date(2000, 1, 1), date(2100, 12, 31)
MAX_DIAS_HISTORICO = 3660            # 10 anos entre a venda ou leitura mais antiga e a mais recente
MAX_DIAS_ESTOQUE_PREENCHIDO = 2_000_000  # SKUs × dias depois de preencher os dias sem leitura
MAX_LINHAS_CSV = 2_000_000
MAX_CARACTERES_CODIGO = 64           # sku, fornecedor e po_id
MAX_CARACTERES_TEXTO = 1000
MAX_LIMITE_COBERTURA_DIAS = 3650
MAX_PERIODO_REVISAO_DIAS = 3650
MAX_CAMPANHAS = 50
# Caracteres de controle (menos tabulação e quebra de linha): o PostgreSQL recusa o byte nulo e a planilha, os demais.
CARACTERES_DE_CONTROLE = r"[\x00-\x08\x0b\x0c\x0e-\x1f]"
