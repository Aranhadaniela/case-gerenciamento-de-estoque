# Decisão de estoque

**App no ar (sem login):** https://case-gerenciamento-de-estoque-production.up.railway.app

Um e-commerce precisa decidir o que comprar e o que fazer com o estoque que não vende, sem estourar o orçamento.

https://github.com/user-attachments/assets/e0278b1c-a58e-4ac3-9b77-76877ed63927

![Visão geral com o capital parado dividido por motivo e a primeira das três decisões, o que comprar agora](docs/imagens/visao-geral.png)

*Ajuda a decidir por onde começar: comprar o que vai faltar ou tratar o dinheiro parado.*

## O que o app responde

1. Quanto dinheiro está parado, e em quê?
2. Quanto se deixou de vender por falta de estoque? (estimativa)
3. O que comprar em 90 dias, quanto e até quando, dentro do orçamento?
4. O que fazer com o estoque parado?
5. Qual nível de serviço adotar?

## Como testar

O app abre vazio. Cada visitante vê só os próprios dados.

### 1. Explorar a demonstração

1. Clique em **Explorar demonstração**. O app carrega os dados fictícios e os parâmetros de exemplo.
2. Veja a **Visão geral**.
3. Abra **Preparar pedidos**, clique no botão, confirme o envio e aguarde. Pode levar alguns minutos.

Os dados fictícios vão de janeiro de 2025 a junho de 2026. O plano simula uma decisão em 1º de julho de 2026.

O app no ar tem limites: o agente roda poucas vezes por dia, e só alguns visitantes podem ter dados ao mesmo tempo. Se aparecer um aviso de limite, tente mais tarde.

### 2. Enviar os 5 CSVs

Este caminho mostra como importar arquivos.

Baixe [`dados_ficticios.zip`](docs/exemplo/dados_ficticios.zip) e descompacte. Dentro há os 5 CSVs e um `LEIA-ME.txt` com os parâmetros. Tudo é inventado.

Na tela **Arquivos**, envie os cinco de uma vez. Todos são necessários.

| Arquivo | Colunas |
|---|---|
| `skus.csv` | `sku, marca, descricao, categoria, status, custo_unitario, preco_venda, fornecedor, unidade_compra, moq` |
| `vendas_diarias.csv` | `sku, data, unidades_vendidas, receita` |
| `estoque_diario.csv` | `sku, data, estoque_disponivel` |
| `compras.csv` | `po_id, fornecedor, sku, data_pedido, data_recebimento, quantidade, unidade` |
| `fornecedores.csv` | `fornecedor, nome_fornecedor` |

Os valores aceitos e a limpeza dos dados estão em [docs/dados.md](docs/dados.md).

Depois, na tela **Parâmetros**, preencha e salve:

| Campo | Valor |
|---|---|
| Orçamento de 90 dias | R$ 250.000,00 |
| Custo de capital | 12% ao ano |
| Armazenagem | 1% ao mês |
| Desconto máximo | 30% |
| Nível de serviço, classes A, B e C | 98%, 95% e 90% |
| Limite de cobertura | 120 dias |
| Período de revisão | 14 dias |
| Campanha "Liquida Inverno" | 10/08/2026 a 17/08/2026 |
| Campanha "Black Friday" | 20/11/2026 a 30/11/2026 |

Por fim, abra a **Visão geral** e as demais telas.

### Outra opção: gerar os dados por script

O mesmo conjunto sai de um script, sempre igual. Baixe o repositório e use uma das formas abaixo, na pasta do projeto.

Com [Docker](https://docs.docker.com/get-docker/) (Linux e macOS):

```bash
mkdir -p dados_exemplo
docker compose run --rm --no-deps --user "$(id -u):$(id -g)" -v "$PWD/backend/scripts:/app/scripts:ro" -v "$PWD/dados_exemplo:/saida" app python -m scripts.gerar_exemplo /saida
```

Ou com Python 3.11 ou mais novo:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m scripts.gerar_exemplo
```

Os arquivos ficam na pasta `dados_exemplo/`, na raiz do projeto. Os parâmetros saem em `dados_exemplo/parametros.json`.

## O que cada tela faz

Nas telas, **compra** é um produto com sua quantidade. **Pedido** é o conjunto de compras de um fornecedor.

### Compras

A planilha baixada traz o plano completo, em seis abas:

- **Resumo:** quanto pedir agora, quanto programar, quanto sobra do orçamento e quanto ficou de fora, com os totais por fornecedor.
- **O que comprar:** as compras que cabem no orçamento, por data, com a situação (pedir agora, programar ou já aprovada).
- **Fora do orçamento:** o que não coube e por quê.
- **Estoque parado:** motivo, capital parado, excedente, ação sugerida e decisão.
- **Como foi calculado:** as regras em frases curtas.
- **Detalhes:** todas as compras, com as colunas técnicas.

![Tela Compras com o uso do orçamento, os grupos Pedir agora, Próximas e Fora do orçamento, e a compra urgente com data limite](docs/imagens/compras.png)

*Ajuda a decidir o que pedir já e o que pode esperar, dentro do orçamento.*

### Estoque parado

A ação sugerida é liquidar, ou pausar compras e avaliar promoção.

![Tela Estoque parado com dois produtos, cada um com motivo, capital parado, custo por ano, ação sugerida e botão Decidir](docs/imagens/estoque-parado.png)

*Ajuda a decidir o que fazer com cada produto que não vende, começando pelo que prende mais dinheiro.*

### Ficha do produto

Traz também as sugestões de compra e a conta passo a passo.

![Ficha de um produto fictício com a situação do estoque e o gráfico de estoque por dia nos últimos 90 dias](docs/imagens/ficha-do-produto.png)

*Ajuda a decidir se é hora de comprar este produto (no print, o Produto fictício 15).*

### Simulador

Nível de serviço é a chance de não faltar produto até a próxima entrega. O app indica um, e você decide se adota.

![Confirmação de troca de nível de serviço com a tabela Atual, Novo e Diferença para orçamento, estoque de segurança e margem perdida](docs/imagens/simulador.png)

*Ajuda a decidir se vale trocar o nível de serviço, vendo o efeito antes de aplicar.*

### Outras telas

| Tela | O que faz |
|---|---|
| **Arquivos** | Envia os cinco CSVs, mostra erros e ajustes automáticos, e apaga os seus dados. |
| **Parâmetros** | Define orçamento, custos, níveis de serviço, prazos e campanhas. |
| **Preparar pedidos** | O agente de IA monta rascunhos por fornecedor (abaixo). |
| **Falta de estoque** | Estima a receita e a margem perdidas. |

## O agente de IA

O agente prepara rascunhos de pedidos de compra. Não é um chat.

![Resultado da preparação na demonstração: texto da IA sobre o pedido ao fornecedor F01 com SKU-015 e SKU-017, e o principal risco e as compras fora do orçamento, calculados pelo app](docs/imagens/agente-resultado.png)

*Resposta real da IA, com dados fictícios.*

![Rascunho de pedido para o Fornecedor Alfa (F01), de R$ 18.883,50 e 330 unidades, com a justificativa da IA, os riscos calculados pelo app, os produtos SKU-015 e SKU-017 e os botões Aprovar e Descartar](docs/imagens/agente-real.png)

*Resposta real da IA, com dados fictícios.*

| Etapa | O que aconteceu neste exemplo |
|---|---|
| O app calculou | SKU-015: pedir em 01/07/2026, 180 unidades, R$ 13.482,00. Sem a compra, o estoque acabaria 2 dias depois da chegada prevista. |
| A IA decidiu | Antecipar a compra do SKU-017 em 3 dias e juntar as duas em um só pedido ao fornecedor F01. |
| Por quê | Para agrupar as compras do mesmo fornecedor. O app calculou que antecipar custa R$ 10,66. |
| O comprador faz | Revisa o pedido de R$ 18.883,50 e escolhe Aprovar ou Descartar. |

A resposta da IA pode variar a cada execução.

**Passo a passo**

1. Você pede a preparação e confirma o envio dos dados.
2. O código calcula quantidades, datas, valores e o que cabe no orçamento.
3. A IA consulta esses resultados por ferramentas do próprio app.
4. A IA decide o que priorizar nos pedidos: o que juntar por fornecedor, o que antecipar e o que segurar, com o motivo. Também aponta riscos e opina sobre o nível de serviço.
5. O código confere cada ação.
6. Você aprova ou descarta cada rascunho. Aprovado, ele vira um texto para copiar.

**Quem faz o quê:** o código calcula, a IA decide o que priorizar e a pessoa aprova.

**O que vai para a IA:** códigos de produto e de fornecedor, datas, quantidades e valores. Vão também classes e avisos do próprio app. Os códigos vão como estão nos seus arquivos.

**O que não vai:** os arquivos, nomes (de fornecedores e de campanhas), marcas e descrições. Também não vão categorias, números de pedido nem as suas observações.

**Proteções**

- Nada é enviado sem a sua confirmação, pedida a cada preparação. Quem publica o app também precisa liberar o envio.
- Há limite de chamadas à IA por preparação e de preparações por dia.
- O app recusa ação inválida, como estourar o orçamento ou misturar fornecedores em um pedido.
- Os riscos mostrados são escritos pelo código. A IA só escolhe quais destacar.
- A tela separa o que é "Texto da IA" do que foi "Calculado pelo app".
- Nada é enviado ao fornecedor.

Só **Preparar pedidos** usa IA. O resto funciona sem ela. O modelo é trocável por configuração (`IA_BASE_URL`, `IA_MODELO` e `IA_CHAVE`), entre serviços no formato da OpenAI com chamada de ferramentas.

Regras completas em [docs/agente.md](docs/agente.md).

## Como a IA foi usada no desenvolvimento

- Um **agente coordenador** (Claude) transformou as regras de negócio em planos e prompts, e revisou cada resultado.
- Um **agente executor** (Claude Code) programou, testou e fez os commits a partir desses planos.
- O **GitHub Copilot** revisou os pull requests.
- **Eu** decidi o escopo e as regras, aprovei cada etapa, testei como usuária e fiz os merges e a publicação.

Dois exemplos reais:

1. **Risco falso.** Em um teste, a IA do app afirmou um risco que não era verdade. Desde então, o texto dos riscos é escrito pelo código.
2. **Arredondamento sem aviso.** O Copilot apontou que valores com mais de 4 casas decimais eram arredondados sem aviso. O envio passou a recusá-los.

## Como é feito

- **Telas:** Vue 3, TypeScript, Vite e ECharts.
- **API:** Python, FastAPI e pandas.
- **Banco:** PostgreSQL.
- **Testes:** pytest e Playwright.
- **Publicação:** Docker, no Railway.

```mermaid
flowchart LR
    CSV[5 CSVs] --> TELAS[Telas]
    TELAS <--> API[API: valida e calcula]
    API <--> DB[(PostgreSQL)]
    API <-->|só em Preparar pedidos| IA[Serviço de IA]
```

| Pasta | O que tem |
|---|---|
| `frontend/src/` | As telas. |
| `backend/app/calculo/` | As regras de negócio, sem banco e sem HTTP. |
| `backend/app/agente/` | O agente de IA e suas conferências. |
| `backend/app/` (demais) | Rotas, serviços, leitura dos CSVs e banco. |
| `backend/tests/` e `frontend/e2e/` | Os testes. |
| `docs/` | Os detalhes técnicos. |

Mais detalhes:

- [Arquitetura, rotas e decisões](docs/arquitetura.md)
- [Regras de cálculo, com fórmulas](docs/calculos.md)
- [Arquivos de entrada e limpeza](docs/dados.md)
- [Agente de IA](docs/agente.md)
- [Segurança e publicação](docs/seguranca.md)
- [Testes](docs/testes.md)

## Rodar no computador

**Com Docker** (precisa do Compose):

```bash
docker compose up --build -d --wait
```

Abra http://localhost:8088. Aqui o agente de IA fica desligado. Para parar: `docker compose down`. Para apagar também o banco: `docker compose down -v`.

**Modo de desenvolvimento** (Python, PostgreSQL e Node.js instalados): siga [docs/rodar.md](docs/rodar.md#modo-de-desenvolvimento-sem-docker). Com o banco e o `backend/.env` prontos, são dois terminais:

```bash
# terminal 1: API
cd backend
source .venv/bin/activate
python -m app.servidor
```

```bash
# terminal 2: telas, em http://localhost:5173
cd frontend
npm install
npm run dev
```

## Limitações e possíveis melhorias

**Limitações**

- Não há login. Um cookie separa os visitantes, e os dados vencem sem uso. Para dados reais de uma empresa, é preciso controle de acesso.
- Venda perdida, plano de compras e simulador são estimativas.
- Os dados entram só por CSV.
- Não há migração de banco: se as tabelas mudarem, ele precisa ser recriado.
- Um código de produto com `/` não abre a ficha nem grava a decisão de estoque parado.
- A conferência dos textos da IA é por palavras e não pega tudo. Por isso a pessoa revisa.

**Possíveis melhorias**

1. Integração com o ERP, para os dados entrarem sem CSV.
2. Login, perfis e histórico de quem aprovou cada pedido.
3. Modelo de IA próprio, em uma máquina virtual com GPU: os dados não sairiam para um serviço externo. O app já aceita outro modelo por configuração. Em troca, há custo fixo, manutenção e nova avaliação de qualidade.
4. Comparar a venda prevista com a real e ajustar a previsão.
5. Avisos de produto perto de faltar e de pedido atrasado.
6. Um conjunto de casos para avaliar o agente antes de trocar de modelo.

Também faltam: backup, migrações do banco e limite de pedidos.
