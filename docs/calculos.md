# Regras de cálculo

Este arquivo explica cada conta do app com a fórmula, uma frase simples e um exemplo pequeno.
Os exemplos usam **números inventados** e foram conferidos rodando as funções de `backend/app/calculo/`.

Palavras que aparecem muito:

- **Data de referência (D):** o dia mais recente que aparece nas vendas ou no estoque. Calculada, nunca digitada.
- **Dia válido:** dia que serve para medir a demanda normal do SKU. Não conta o dia em que o estoque estava zerado
  (ruptura), o dia em que a conta de estoque deu negativa e foi corrigida (ajustado), os dias de campanha e os dias
  sem leitura de estoque.
- **Valor desconhecido:** o app guarda como *vazio* (`null` na API), nunca como zero. Ver o README, seção 7.

Os limites numéricos (90 dias, 180 dias, 30 dias válidos etc.) ficam todos em
`backend/app/calculo/constantes.py`.

## Exemplo-base

Quase todos os exemplos abaixo usam o mesmo produto inventado:

| Dado | Valor |
|---|---|
| Custo unitário | R$ 10,00 |
| Preço de venda | R$ 25,00 |
| Demanda diária (d) | 4 unidades |
| Desvio da demanda (σd) | 1,58 unidade |
| Prazo de entrega (L) | 6 dias |
| Desvio do prazo (σL) | 1 dia |

## 1. Classe ABC

**Frase:** separa os produtos que mais faturam (A) dos que faturam pouco (C).

- Soma a receita de cada SKU nos últimos **180 dias**, do maior para o menor.
- Um SKU é **A** se a receita acumulada *antes dele* é **menor que 80%** do total. É **B** se for menor que 95%.
  Senão é **C**. Quem cruza a linha dos 80% ainda é A.
- SKU sem receita no período é sempre **C**.

**Exemplo:** quatro SKUs faturaram 500, 300, 150 e 50 (total 1.000).

| SKU | Receita | Acumulado antes | Classe |
|---|---|---|---|
| SKU-001 | 500 | 0% | A |
| SKU-002 | 300 | 50% | A |
| SKU-003 | 150 | 80% | B (80% não é menor que 80%) |
| SKU-004 | 50 | 95% | C (95% não é menor que 95%) |

## 2. Demanda

**Frase:** quanto o produto vende por dia quando está tudo normal.

- Janela: os últimos **90 dias** até D.
- `d` = média de unidades vendidas nos **dias válidos** (dia válido sem venda conta como zero).
- `σd` = desvio padrão amostral dessas vendas (divide por *n − 1*).
- Campanhas: ficam fora da conta tanto as cadastradas quanto as **mesmas datas um ano antes**.
- Menos de **30 dias válidos**: a conta é feita, mas o SKU recebe a marca `pouco_historico`.
- **Nenhum** dia válido: a demanda fica **desconhecida** (não é zero). O SKU aparece como `sem_dados_demanda`.

**Exemplo:** cinco dias válidos com vendas 3, 5, 4, 6 e 2.
`d = 20 ÷ 5 = 4` e `σd = √((1+1+0+4+4) ÷ 4) = √2,5 = 1,58`. Com só 5 dias, o app marcaria `pouco_historico`.

## 3. Prazo de entrega (lead time)

**Frase:** quantos dias o fornecedor leva entre o pedido e a chegada.

- Mede `data_recebimento − data_pedido` dos pedidos já recebidos.
- Usa os pedidos **do próprio SKU** se houver pelo menos **5**. Senão, usa todos os pedidos **do fornecedor** do SKU.
  Se nem isso existir, o prazo é desconhecido (`sem_dados`).
- `L` é a média e `σL` o desvio amostral (com um pedido só, `σL = 0`).
- Na simulação de compras, `L` é **arredondado para cima** (dia inteiro).

**Exemplo:** o SKU não tem pedidos recebidos. O fornecedor tem três: 5, 6 e 7 dias.
Usa o fornecedor: `L = 6` e `σL = 1`.

## 4. Estoque de segurança

**Frase:** a folga que protege contra vendas acima do normal e entregas atrasadas.

```
z  = inversa da curva normal para o nível de serviço (95% → 1,645)
ES = z × raiz( L × σd² + d² × σL² )
```

O nível de serviço vem dos parâmetros, por classe. No `parametros.json` dos dados fictícios: A 98%, B 95%, C 90%.

**Exemplo (95%):** `ES = 1,645 × √(6 × 2,5 + 4² × 1²) = 1,645 × √31 = 1,645 × 5,568 = 9,16` unidades.

Casos especiais: sem demanda conhecida ou sem prazo, o ES fica vazio. Demanda zero (dias válidos sem venda): ES = 0.

## 5. Ponto de pedido

**Frase:** o nível de estoque em que é hora de pedir mais.

```
PP = d × L + ES
```

**Exemplo:** `PP = 4 × 6 + 9,16 = 33,16` unidades. Se o estoque mais os pedidos a caminho chegarem a 33 ou menos, pede-se.

Produto **descontinuado** nunca recebe ponto de pedido (não se compra), mas a demanda e o ES continuam visíveis.

## 6. Ruptura e venda perdida (estimativa)

**Frase:** quanto se deixou de vender nos dias em que faltou produto.

Para cada dia de ruptura (estoque zerado, sem ser dia ajustado) de um SKU **ativo**:

```
demanda estimada = média das vendas dos dias válidos entre 28 dias antes e 28 dias depois
unidades perdidas = maior entre (demanda estimada − vendido no dia) e 0
receita perdida   = unidades perdidas × preço de venda
margem perdida    = unidades perdidas × (preço de venda − custo)
```

Com menos de **7 dias válidos** em volta, o dia fica **sem estimativa** (vazio; não soma nas perdas e é contado à parte).
Os totais saem para os últimos 90 dias e para todo o histórico.

**Exemplo:** em volta do dia de ruptura há 14 dias válidos vendendo 4 por dia. No dia faltou produto e saiu 1 unidade.
Perdidas = 4 − 1 = **3 unidades** → receita perdida 3 × 25 = **R$ 75,00**; margem perdida 3 × 15 = **R$ 45,00**.

**Limite:** em dias de campanha usa-se a demanda normal, então a perda real foi maior. O valor fica **subestimado**.

## 7. Estoque parado

**Frase:** produto com estoque que não está girando.

Cada SKU tem no máximo **um motivo**, o primeiro que valer, nesta ordem:

1. **descontinuado com estoque**;
2. **sem venda há 90 dias ou mais** com estoque (nunca ter vendido também conta);
3. **cobertura acima do limite**: `cobertura = estoque ÷ demanda diária` maior que o limite (120 dias no `parametros.json` dos dados fictícios; exatamente no limite não conta).

```
excedente         = todo o estoque (motivos 1 e 2)  |  estoque − limite × d (motivo 3)
capital parado    = estoque × custo
custo anual       = capital × (custo do capital ao ano + 12 × custo de armazenagem ao mês)
preço mínimo      = preço de venda × (1 − desconto máximo)
```

A ação sugerida é *liquidar* (motivos 1 e 2) ou *pausar compras e avaliar promoção* (motivo 3). Se o preço mínimo ficar abaixo
do custo, o item vem com `abaixo_do_custo`.

Outras marcas: **item novo** (primeira leitura de estoque há menos de 90 dias; continua sendo classificado normalmente) e
**não avaliado** (SKU ativo com estoque, sem motivo e sem demanda conhecida ou com demanda zero, então não há cobertura).

**Exemplo** (limite 120 dias, custo do capital 12% ao ano, armazenagem 1% ao mês, desconto máximo 30%):
estoque 300, d = 2 por dia, custo R$ 10, preço R$ 25.

- Cobertura = 300 ÷ 2 = 150 dias, acima de 120 → parado por cobertura.
- Excedente = 300 − 120 × 2 = **60 unidades** = R$ 600,00. Capital parado = **R$ 3.000,00**.
- Custo anual = 3.000 × (0,12 + 12 × 0,01) = **R$ 720,00**.
- Preço mínimo = 25 × 0,70 = **R$ 17,50** (acima do custo de R$ 10).

## 8. Compras dos próximos 90 dias

**Frase:** dia a dia, quando e quanto comprar para o estoque não acabar.

A simulação tem **90 dias de decisão**, começando em D + 1. De manhã de cada dia *t*:

```
posição            = estoque do fim de ontem + pedidos que ainda não chegaram
ponto de pedido do dia = previsão dos dias t até t+L−1 + ES
se posição ≤ ponto de pedido do dia:
    quantidade = previsão dos dias t até t+L+R−1 + ES − posição     (R = período de revisão)
    quantidade é arredondada para cima ao lote (pedido mínimo; × 12 se a compra é em caixa de 12)
    o pedido sai em t e chega em t + L
```

- **Previsão do dia** = demanda diária × **fator da campanha** (1 fora de campanha).
- **Fator da campanha:** estimado com o **ano anterior**. Para cada SKU, compara a venda média nos dias da campanha (sem
  ruptura) com a média dos 28 dias válidos anteriores. `fator = soma das médias da campanha ÷ soma das médias normais`.
  Nunca fica abaixo de 1. Sem histórico suficiente, vale 1 e o app avisa.
- **Pedidos em aberto** chegam em `data_pedido + L`. Se isso já passou, entram no primeiro dia e são marcados como atrasados.
- A simulação **supõe que todas as sugestões serão compradas**. O orçamento só é aplicado depois.
- Só SKUs **ativos** com demanda, prazo e leitura de estoque conhecidos entram. Os outros aparecem em "não avaliados".

**Exemplo:** estoque 50, vende 10 por dia, `L = 10`, `R = 5`, ES = 0.

- Posição 50 ≤ ponto de pedido 10 × 10 = 100: **pede no primeiro dia**.
- Quantidade = 10 × 15 − 50 = **100 unidades**.
- Se o SKU é comprado em caixas com pedido mínimo de 2 caixas (lote de 24 unidades): 100 ÷ 24 = 4,17 → 5 lotes = **120 unidades** (10 caixas).
- O estoque projetado zera no 5º dia, e a compra chega no 11º: a sugestão vem com `chega_depois_da_falta`.

### Data em que o estoque acaba

É só informação. O app projeta o estoque com os pedidos em aberto e as sugestões **anteriores** do mesmo SKU, sem a própria sugestão.
Se o saldo já está zerado na véspera da chegada, a data é o primeiro dia dessa sequência sem estoque e `chega_depois_da_falta` é
verdadeiro. Senão, é o primeiro dia sem estoque depois da chegada, ou vazia se não acabar nos 90 dias. Isso nunca muda quantidades,
datas de pedido ou valores.

## 9. Orçamento

**Frase:** com dinheiro limitado, compra primeiro o que protege mais margem por real gasto.

```
unidades protegidas = unidades da compra que cobrem demanda que, sem ela, faltaria
margem protegida    = unidades protegidas × (preço − custo)
prioridade          = margem protegida ÷ valor da compra
```

- Escolhe sempre a sugestão de **maior prioridade** que **cabe no saldo** (empate: ordem do código do SKU).
- A segunda compra de um SKU só concorre depois que a primeira for aprovada. Se a primeira ficar de fora, as seguintes também.
- Margem unitária zero ou negativa: a compra fica fora (`margem_negativa_ou_zero`).
- Compra sem unidades protegidas (só reforça o estoque de segurança) tem prioridade 0.
- Pedidos em aberto **não consomem** o orçamento (aparecem à parte).

**Grupos** de cada sugestão: `agora` (cabe no orçamento e o pedido é no primeiro dia), `proximas` (cabe e o pedido é depois) e
`fora_do_orcamento`. Agora + próximas = valor usado do orçamento.

**Exemplo:** orçamento R$ 800.

| SKU | Valor | Margem protegida | Prioridade | Resultado |
|---|---|---|---|---|
| SKU-A | 400 | 800 | 2,0 | aprovada em 1º (saldo 400) |
| SKU-C | 500 | 1.000 | 2,0 | **não cabe** (500 > 400) |
| SKU-B | 300 | 300 | 1,0 | aprovada em 2º (saldo 100) |

## 10. Simulador de nível de serviço

**Frase:** mostra quanto custa e quanto protege cada nível de serviço, sem mudar nada no banco.

Cenários: 90%, 95%, 98% e 99% para todos, mais o nível **por classe** dos parâmetros (marcado `em_uso`) e, se pedido, um nível
informado (entre 50% e 99,9%). Para cada SKU avaliado:

```
s                 = raiz( L × σd² + d² × σL² )
estoque de seg.   = z × s
capital           = estoque de segurança × custo
custo anual       = capital × (custo do capital ao ano + 12 × custo de armazenagem ao mês)
falta por ciclo   = s × ( φ(z) − z × (1 − Φ(z)) )            (φ e Φ: curva normal padrão)
ciclos por ano    = 365 ÷ período de revisão
margem perdida/ano = falta por ciclo × ciclos por ano × (preço − custo)     (margem ≤ 0 não conta)
```

A comparação usa o cenário de **90% para todos** como referência:

```
margem protegida = margem perdida (90%) − margem perdida (cenário)
custo extra      = custo anual (cenário) − custo anual (90%)
ganho líquido    = margem protegida − custo extra
```

Os valores negativos são mantidos. A margem perdida em 90 dias é `margem do ano × 90 ÷ 365`.

**Exemplo** (produto-base, revisão de 14 dias, custo do capital 12% ao ano, armazenagem 1% ao mês): `s = √31 = 5,568`.

| Cenário | z | Estoque de seg. | Capital | Custo anual | Falta por ciclo | Margem perdida/ano |
|---|---|---|---|---|---|---|
| 90% | 1,282 | 7,14 | R$ 71,35 | R$ 17,12 | 0,264 | R$ 103,08 |
| 95% | 1,645 | 9,16 | R$ 91,58 | R$ 21,98 | 0,116 | R$ 45,49 |

Passar de 90% para 95%: margem protegida = 103,08 − 45,49 = **R$ 57,59**; custo extra = 21,98 − 17,12 = **R$ 4,85**;
ganho líquido = **R$ 52,74 por ano**.

**Cuidados:** "dentro do orçamento" (90 dias de compras) e a margem perdida anual medem coisas diferentes. Não some uma com a outra.
É uma estimativa para comparar cenários, não uma previsão.
