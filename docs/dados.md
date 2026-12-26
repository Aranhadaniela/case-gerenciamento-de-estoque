# Arquivos de entrada e limpeza

[Voltar ao README](../README.md)

## Os cinco arquivos

Todos em CSV, UTF-8, com datas no formato `AAAA-MM-DD`. A primeira linha é o cabeçalho.

| Arquivo | Colunas |
|---|---|
| `skus.csv` | `sku, marca, descricao, categoria, status, custo_unitario, preco_venda, fornecedor, unidade_compra, moq` |
| `vendas_diarias.csv` | `sku, data, unidades_vendidas, receita` |
| `estoque_diario.csv` | `sku, data, estoque_disponivel` |
| `compras.csv` | `po_id, fornecedor, sku, data_pedido, data_recebimento, quantidade, unidade` |
| `fornecedores.csv` | `fornecedor, nome_fornecedor` |

- `status` é `ativo` ou `descontinuado`. `unidade` e `unidade_compra` são `un` ou `cx 12 un` (caixa com 12).
- Pedido **em aberto** é a linha de `compras.csv` com `data_recebimento` vazia.
- Os parâmetros (orçamento, nível de serviço etc.) não vão em CSV: são preenchidos na tela Parâmetros (rota `PUT /api/parametros`).

O app não traz dados. Para testar, há um conjunto **fictício** completo (30 SKUs, 18 meses até 2026-06-30). Há uma cópia pronta em
[`exemplo/dados_ficticios.zip`](exemplo/dados_ficticios.zip). Os CSVs também podem ser criados em `dados_exemplo/` pelo script `scripts.gerar_exemplo` (ver [como gerar](rodar.md#passo-4-banco-e-dados-fictícios-opcional)).

## Limpeza dos dados

O app **valida tudo antes de gravar** e só grava se não houver nenhum erro (tudo ou nada).

**O que ele corrige sozinho** (e avisa, com a quantidade, em `GET /api/situacao`):

- linhas de venda ou de estoque **idênticas e repetidas** são reduzidas a uma;
- compras em **caixa** (`cx 12 un`) são convertidas para unidades (×12); a quantidade e a unidade originais ficam guardadas;
- estoque **negativo** é tratado como leitura inválida e descartado;
- **dias sem leitura** de estoque são preenchidos pela conta: saldo anterior + recebido − vendido;
- se a conta der **negativa**, o saldo vira zero e o dia fica marcado como `ajustado` (e não conta como ruptura nem como dia válido);
- vendas **antes da primeira leitura** de estoque são mantidas, com alerta (o saldo anterior não é inventado).

**O que ele recusa** (erro `422`, com arquivo, linha, campo, motivo e como corrigir; todos os erros de uma vez):

- arquivo ausente, vazio, fora de UTF-8 ou mal formatado, e coluna obrigatória faltando;
- campo obrigatório vazio, número ou data inválidos (data só como `AAAA-MM-DD`), `status` ou unidade fora dos valores aceitos;
- `custo_unitario` ou `preco_venda` menores ou iguais a zero;
- `custo_unitario`, `preco_venda` ou `receita` com **mais de 4 casas decimais** (o banco guarda 4; zeros no fim são aceitos; dígitos além da precisão do computador, como em `1.00000000000000000001`, não são detectados);
- SKU ou fornecedor que não está no cadastro; chave repetida; mesma data de venda ou estoque com valores diferentes;
- `data_recebimento` antes de `data_pedido`;
- coluna repetida no cabeçalho, bytes nulos ou caracteres de controle;
- valor grande demais para o banco (quantidades até 2.147.483.647 unidades, já convertidas de caixa; dinheiro até
  9.999.999.999,9999) ou `custo_unitario`/`preco_venda` abaixo de 0,0001;
- data fora de 2000-01-01 a 2100-12-31, mais de 3660 dias entre a venda ou leitura mais antiga e a mais recente, ou mais de
  2.000.000 de linhas de estoque (SKUs × dias) depois do preenchimento;
- saldo diário de estoque, já preenchido pela conta, acima de 2.147.483.647 unidades em algum dia;
- nenhuma leitura de estoque válida (zero ou mais);
- `sku`, `fornecedor` e `po_id` com mais de 64 caracteres, outros textos com mais de 1000, ou arquivo com mais de 2.000.000 de linhas.

Os parâmetros também têm teto: `limite_cobertura_dias` e `periodo_revisao_dias` até 3650, datas de campanha de
2000-01-01 a 2100-12-31, até 50 campanhas e nome de campanha até 200 caracteres.

As mensagens de erro **nunca repetem o valor do dado**, só dizem onde está o problema.

**Por que valor desconhecido não vira zero:** zero é uma informação ("vendeu zero"); desconhecido é a falta dela. Um produto
que ficou em ruptura os 90 dias não *vende zero*: não dá para saber quanto venderia. Se isso virasse zero, o app diria que não
precisa comprar justamente o que está faltando. Por isso, demanda ou prazo desconhecidos ficam **vazios**, o SKU vai para a lista de
"sem dados para avaliar" e nunca entra nas compras com um número inventado.
