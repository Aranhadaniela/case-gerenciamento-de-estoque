# Decisão de estoque

Aplicativo que ajuda a decidir **o que fazer com o estoque** de um e-commerce de algumas centenas de SKUs,
ativos e descontinuados. Este repositório tem o **backend** (`backend/`, uma API em Python) e o
**frontend** (`frontend/`, em Vue), com as [telas](#as-telas) para usar o app no navegador (ver [Frontend](#frontend)).

Tudo o que o app mostra é **recalculado na hora** a partir dos dados carregados. Nenhum resultado de cálculo é salvo no banco (os
rascunhos do [agente de IA](#10-agente-de-ia-rascunhos-de-pedidos) são documentos que a pessoa aprova, por isso são gravados).

O app não tem login: cada visitante tem um [espaço separado](#11-um-espaço-por-visitante). Ele **abre vazio** e pede os
CSVs de quem está usando.

## Sumário

1. [O que o app faz](#1-o-que-o-app-faz)
2. [Como rodar](#2-como-rodar)
3. [Como testar](#3-como-testar)
4. [Arquitetura](#4-arquitetura)
5. [Rotas da API](#5-rotas-da-api)
6. [Regras de cálculo (resumo)](#6-regras-de-cálculo-resumo)
7. [Limpeza dos dados](#7-limpeza-dos-dados)
8. [Segurança](#8-segurança)
9. [Decisões e limites](#9-decisões-e-limites)
10. [Agente de IA: rascunhos de pedidos](#10-agente-de-ia-rascunhos-de-pedidos)
11. [Um espaço por visitante](#11-um-espaço-por-visitante)

---

## 1. O que o app faz

O app lê arquivos CSV com cadastro, vendas, estoque e compras, e responde cinco perguntas:

1. **Quanto dinheiro está parado e em quê?** Capital em estoque, dividido entre giro normal, itens parados (por motivo)
   e produtos que não deu para avaliar.
2. **Quanto se deixou de vender por falta de produto?** Receita perdida por ruptura (unidades, receita e margem), nos
   últimos 90 dias e em todo o histórico. É uma **estimativa**.
3. **O que comprar nos próximos 90 dias, quanto e quando, dentro do orçamento?** Sugestões de compra por SKU, com a
   data limite do pedido, a chegada prevista e o que cabe no orçamento.
4. **O que fazer com o estoque que não gira?** Lista de produtos parados com ação sugerida (liquidar, ou pausar compras e
   avaliar promoção), preço mínimo e o custo anual de mantê-los. Cada item tem um status de decisão.
5. **Qual equilíbrio entre caixa e nível de serviço?** Um simulador compara níveis de serviço (90%, 95%, 98%, 99% e o dos
   parâmetros) mostrando capital, custo anual e margem protegida. A API devolve o cenário de maior ganho líquido estimado, e
   a tela o mostra como **recomendado**. Nada é mudado sozinho: quem decide altera os parâmetros.

### As telas

| Tela | Endereço | O que mostra |
|---|---|---|
| Visão geral | `/` | Capital parado, o que fazer agora (compras, estoque parado, receita perdida) e quantos produtos ficaram sem leitura de estoque. Sem dados, a entrada para enviar os arquivos. |
| Preparar pedidos | `/preparar-pedidos` | Roda o [agente de IA](#10-agente-de-ia-rascunhos-de-pedidos); aprovar, descartar e copiar a mensagem de cada pedido. |
| Compras | `/compras` | O que comprar, quanto e até quando; marca o que já foi aprovado e baixa a planilha. |
| Estoque parado | `/estoque-parado` | Produtos parados, o total, o valor ainda sem decisão e a decisão de cada um. |
| Ruptura | `/ruptura` | Receita e margem perdidas estimadas por falta de produto. |
| Simulador | `/simulador` | Compara os níveis de serviço e destaca o recomendado. |
| Ficha do produto | `/skus/:sku` | Situação, gráfico, sugestões e a conta passo a passo de um produto. |
| Arquivos | `/arquivos` | Envio dos cinco CSVs, os ajustes automáticos e o botão de apagar os dados. |
| Parâmetros | `/parametros` | Orçamento, níveis de serviço, prazos e campanhas. |

Nas telas, **compra** é o item (um produto e sua quantidade) e **pedido** é o conjunto de compras de um fornecedor.

### Os cinco arquivos de entrada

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
- Os parâmetros (orçamento, nível de serviço etc.) não vão em CSV: são gravados pela API (`PUT /api/parametros`).

O app não traz dados. Para testar, há um conjunto **fictício** completo (30 SKUs, 18 meses até 2026-06-30). **Os CSVs não ficam no
repositório:** são criados em `dados_exemplo/` pelo script `scripts.gerar_exemplo` (ver [passo 4](#passo-4-banco-e-dados-fictícios-opcional)).

---

## 2. Como rodar

### Com Docker (o jeito mais curto)

Precisa só do [Docker](https://docs.docker.com/get-docker/) com o Compose. Na pasta do projeto:

```bash
docker compose up --build -d --wait    # monta a imagem e sobe o app e um PostgreSQL só dele
```

Abra **http://localhost:8088**. O app pede os cinco CSVs. Para experimentar com dados fictícios, crie-os assim
(Linux e macOS) e envie os de `dados_exemplo/` pela tela; depois, preencha a tela Parâmetros:

```bash
mkdir -p dados_exemplo
docker compose run --rm --no-deps --user "$(id -u):$(id -g)" -v "$PWD/backend/scripts:/app/scripts:ro" -v "$PWD/dados_exemplo:/saida" app python -m scripts.gerar_exemplo /saida
```

Para desligar: `docker compose down` (os dados ficam) ou `docker compose down -v` (apaga o banco). O app usa a porta
`8088` e o banco a `5443`, só nesta máquina. O agente de IA fica desligado.

As instruções abaixo são para desenvolver, sem Docker.

### Requisitos

- **Python 3.11 ou mais novo** (testado com 3.12).
- **PostgreSQL 16** (testado com 16.16).
- Um terminal. Os comandos abaixo valem para **macOS e Linux**; onde muda no **Windows**, está indicado.
- As bibliotecas e suas versões exatas estão em [`backend/requirements.txt`](backend/requirements.txt).

### Passo 1: criar o usuário e os dois bancos no PostgreSQL

O app usa **dois bancos**: `estoque` (o de uso) e `estoque_teste` (só para os testes). Abra o `psql` como administrador:

- Linux: `sudo -u postgres psql`
- macOS: `psql postgres`
- Windows: abra o "SQL Shell (psql)" que vem com o instalador.

Depois digite (troque a senha de exemplo por uma sua):

```sql
CREATE ROLE estoque_app WITH LOGIN PASSWORD 'troque-esta-senha';
CREATE DATABASE estoque OWNER estoque_app;
CREATE DATABASE estoque_teste OWNER estoque_app;
```

### Passo 2: ambiente virtual e dependências

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows (PowerShell): .venv\Scripts\Activate.ps1   |  cmd: .venv\Scripts\activate.bat
pip install -r requirements.txt
```

No Windows, use `py` no lugar de `python3` se o comando não for encontrado. **Todos os comandos seguintes rodam dentro de
`backend/`, com o ambiente virtual ativado.**

### Passo 3: arquivo `.env`

```bash
cp .env.example .env             # Windows: copy .env.example .env
```

Abra `backend/.env` e troque `TROQUE_A_SENHA` pela senha do passo 1. O arquivo `.env` **nunca** deve ir para o repositório
(o `.gitignore` já o ignora). Variáveis:

| Variável | Para que serve | Padrão |
|---|---|---|
| `DATABASE_URL` | banco de uso (`estoque`) | sem padrão (obrigatória) |
| `DATABASE_URL_TESTE` | banco dos testes (`estoque_teste`); o nome tem de terminar em `_teste` | sem padrão |
| `FRONTEND_URL` | único endereço aceito pelo CORS e pela checagem de `Origin` | `http://localhost:5173` |
| `API_PORT` | porta da API em desenvolvimento (o endereço é sempre `127.0.0.1`) | `8000` |
| `MAX_UPLOAD_MB` | tamanho máximo de cada CSV enviado | `25` (container: `10`) |
| `IA_BASE_URL` | endereço do modelo, no formato da OpenAI ([agente](#10-agente-de-ia-rascunhos-de-pedidos)) | Gemini |
| `IA_MODELO` | nome do modelo | sem padrão (só para o agente) |
| `IA_CHAVE` | chave do provedor | sem padrão (só para o agente) |
| `IA_PERMITIR_DADOS_PROPRIOS` | `true` libera o agente a enviar dados à IA; com `false`, ele não roda | `false` |
| `IA_RODADAS_POR_ESPACO_DIA` | rodadas do agente por espaço, nas últimas 24 horas | `5` |
| `IA_RODADAS_POR_DIA` | rodadas do agente somando todos os espaços, nas últimas 24 horas | `20` |
| `ESPACO_HORAS` | validade de um espaço, contada do último uso | `24` |
| `LIMITE_ESPACOS_COM_DADOS` | espaços com CSVs próprios ao mesmo tempo | `10` (container: `5`) |
| `COOKIE_SECURE` | cookie só por HTTPS. `false` **só** em desenvolvimento; publicado, precisa ser `true` | `true` (no `.env.example`: `false`) |

### Passo 4: banco e dados fictícios (opcional)

**Ao subir, a API cria as tabelas, vazias.** Não há carga inicial: os dados entram por `POST /api/dados`.

Para experimentar sem dados seus, gere os arquivos fictícios e envie-os à mão:

```bash
python -m scripts.gerar_exemplo      # cria os CSVs e o parametros.json em dados_exemplo/
```

O gerador simula 30 produtos inventados, dia a dia, e inclui de propósito os casos que o app trata (ruptura, item parado,
compra em caixa, pedido em aberto, vendas repetidas, estoque negativo, dias sem leitura). Ele usa semente fixa e a versão do
`numpy` está fixada em `requirements.txt`, então os arquivos saem **sempre iguais**. Rodá-lo de novo sobrescreve os de
`dados_exemplo/`. Para gerar em outra pasta: `python -m scripts.gerar_exemplo CAMINHO_DA_PASTA`. A pasta `dados_exemplo/`
serve aos testes, aos [scripts de conferência](#scripts-de-conferência), ao `testar_agente` e ao envio manual; a API não a lê.

**Banco criado por uma versão anterior:** as tabelas mudaram e não há migração. A API não sobe e pede para rodar:

```bash
python -m scripts.recriar_banco      # APAGA todas as tabelas do app e cria de novo; pede o nome do banco
```

### Passo 5: subir a API e testar em `/docs`

```bash
python -m app.servidor
```

O terminal mostra `API em http://127.0.0.1:8000/docs`. Abra esse endereço no navegador (página de documentação interativa).
O app abre vazio: `GET /api/situacao` responde com `tem_dados: false`, e as rotas de cálculo, `409 dados_nao_carregados`.

Envie os 5 CSVs em `POST /api/dados` e os parâmetros em `PUT /api/parametros`, em qualquer ordem (sem parâmetros, o cálculo
responde `409 parametros_ausentes`). Para experimentar, use os arquivos de `dados_exemplo/`. Pelo `/docs`, o navegador guarda o
cookie sozinho. Pelo terminal, guarde-o em um arquivo **fora do repositório** e use sempre o mesmo:

```bash
C=~/estoque-cookie.txt; P=/caminho/da/sua/pasta
curl -b $C -c $C http://127.0.0.1:8000/api/dados \
  -F skus=@$P/skus.csv -F vendas=@$P/vendas_diarias.csv -F estoque=@$P/estoque_diario.csv \
  -F compras=@$P/compras.csv -F fornecedores=@$P/fornecedores.csv
curl -b $C -c $C -X PUT http://127.0.0.1:8000/api/parametros -H 'Content-Type: application/json' -d @$P/parametros.json
```

O terminal e o navegador são **visitantes diferentes**: o que um envia, o outro não vê.

**Para parar a API:** volte ao terminal onde ela roda e aperte `Ctrl + C`.

### Scripts de conferência

Para checar uma conta à mão, sem a API e sem banco. Leem `dados_exemplo/` (gerado se faltar) ou, com `--pasta CAMINHO`, uma
pasta com os 5 CSVs e o `parametros.json`:

```bash
python -m scripts.ver_sku SKU-001                  # demanda, prazo, estoque de segurança e ponto de pedido de um SKU
python -m scripts.ver_totais                       # totais de ruptura e de estoque parado (aceita um SKU)
python -m scripts.ver_compras                      # totais de compras (aceita um SKU: simulação dia a dia)
python -m scripts.ver_simulador                    # compara os níveis de serviço (aceita --nivel 97,5)
```

### Erros comuns e o que aparece

Nos erros de conexão, a API **não sobe**: o terminal mostra o erro e termina com `ERROR: Application startup failed. Exiting.`

| Situação | O que o app mostra | O que fazer |
|---|---|---|
| **PostgreSQL desligado** | `sqlalchemy.exc.OperationalError: (psycopg.OperationalError) connection failed: connection to server at "127.0.0.1", port 5432 failed: Connection refused` e `Is the server running on that host and accepting TCP/IP connections?` | Ligue o serviço do PostgreSQL e confira a porta em `DATABASE_URL`. |
| **Banco inexistente** | `... FATAL:  database "estoque" does not exist` | Refaça o `CREATE DATABASE` do passo 1 e confira o nome no fim de `DATABASE_URL`. |
| **Senha errada no `.env`** | `... FATAL:  password authentication failed for user "estoque_app"` | Corrija a senha em `DATABASE_URL` (e em `DATABASE_URL_TESTE`) para a mesma do `CREATE ROLE`. |
| **`DATABASE_URL` ausente** | `RuntimeError: DATABASE_URL não definida. Copie .env.example para .env e preencha.` | Crie o `backend/.env` (passo 3). |
| **Porta já em uso** | A API chega a imprimir `Application startup complete.` e em seguida `ERROR:    [Errno 98] error while attempting to bind on address ('127.0.0.1', 8000): address already in use` (o número e o texto mudam no macOS e no Windows) | Feche o outro programa que usa a porta, ou mude `API_PORT` no `.env`. |
| **Comando fora de `backend/`** | `Error while finding module specification for 'app.servidor' (ModuleNotFoundError: No module named 'app')` | Entre em `backend/` (`cd backend`) e rode de novo. |

O script que usa banco (`recriar_banco`) lê o mesmo `.env`; com o banco fora do ar ele termina com o mesmo erro de conexão. Se o banco cair **depois** que a API subiu, quem chama recebe `500` com `"codigo": "erro_interno"` (sem detalhes)
e o detalhe fica só no terminal da API.

### Frontend

Precisa do **Node.js 24.15 ou mais novo** (ou 22.22.2+ da linha 22). Com a API no ar ([passo 5](#passo-5-subir-a-api-e-testar-em-docs)),
em outro terminal:

```bash
cd frontend
npm install
npm run dev        # abra http://localhost:5173
```

Abra sempre por **`http://localhost:5173`**: é o único endereço que a API aceita. Por `127.0.0.1:5173`, o envio é
recusado. A porta é fixa; se estiver ocupada, o Vite não sobe. Em desenvolvimento por HTTP, use `COOKIE_SECURE=false`
no `backend/.env` (ver `.env.example`).

`npm run build` confere os tipos e gera `frontend/dist`.

**Tipos da API:** `frontend/src/tipos/api.gerado.ts` é gerado a partir do `/openapi.json`, vai para o Git e não é
editado à mão. Quando a API mudar, com ela ligada na porta 8000:

```bash
cd frontend
npm run tipos
```

**Como está organizado** (`frontend/src`): `paginas/` (uma por tela), `componentes/`, `composables/` (buscam os dados e
controlam carregando, erro e sucesso), `api/` (o único lugar com `fetch`), `tipos/`, `rotas/` e `estilos/`. O caminho é
sempre página → composable → api → backend. O frontend não faz contas de estoque.

As chamadas usam **caminho relativo** (`/api/...`): em desenvolvimento passam pelo proxy do Vite
(`frontend/vite.config.ts`); publicado, o app e a API precisam ficar no mesmo endereço. Para o navegador é a mesma
origem, então o cookie funciona sem CORS com credenciais (que fica desligado). `FRONTEND_URL` é o endereço que o
navegador mostra: é o valor aceito na checagem de `Origin`.

#### Testes de navegador (Playwright)

Uma vez só, dentro de `frontend/`:

```bash
npm install
npx playwright install chromium     # se o Linux reclamar de bibliotecas: sudo npx playwright install-deps chromium
```

Depois:

```bash
npm run e2e              # tudo: simulados e integração
npm run e2e:simulados    # só os simulados: não precisa de Python, API nem banco
npm run e2e:ver          # abre a interface do Playwright
```

Os testes sobem a própria API (porta **8001**, por `backend/scripts/api_teste.py`) e o próprio Vite (porta **5174**), e
usam **só o banco `estoque_teste`**. Se uma dessas portas estiver ocupada, eles param. Não rode `python -m pytest` ao
mesmo tempo: os dois usam o mesmo banco. Os CSVs fictícios são gerados em uma pasta temporária e apagados no fim.

O `api_teste.py` pega do `backend/.env` apenas `DATABASE_URL_TESTE`, e usa o `.venv` de `backend/`. Se o `.venv` e o
`.env` estiverem em **outra cópia do repositório**, informe os dois por variável de ambiente (ajuste o caminho):

```bash
export PYTHON_TESTE=/caminho/da/outra/copia/backend/.venv/bin/python
export DATABASE_URL_TESTE="$(sed -n 's/^DATABASE_URL_TESTE=//p' /caminho/da/outra/copia/backend/.env)"
npm run e2e
```

Estão em `frontend/e2e/`: `integracao/` (API de verdade), `simulados/` (respostas simuladas) e `apoio/`. Quando um teste
falha, o print e o trace ficam em `frontend/test-results/` (`npx playwright show-trace caminho/do/trace.zip`).

---

## 3. Como testar

Dentro de `backend/`, com o ambiente virtual ativado:

```bash
python -m pytest -q
```

Os testes usam **só dados fictícios** (gerados de novo em `dados_exemplo/` a cada execução e enviados como um visitante enviaria) e rodam em um banco **separado**, `estoque_teste` (variável `DATABASE_URL_TESTE`).
O motivo: cada teste de banco **apaga o que há nas tabelas** (ou as recria) para começar do zero. Os cenários demorados são copiados para um esquema à parte do próprio `estoque_teste` e restaurados de lá. Isso nunca pode acontecer no banco de uso.
Por isso o `conftest.py` tem travas e aborta a execução se:

- `DATABASE_URL_TESTE` for igual a `DATABASE_URL`;
- o nome do banco de testes não terminar em `_teste`.

Se `DATABASE_URL_TESTE` não estiver definida, os testes de banco são **ignorados** (os de cálculo puro continuam).
Os testes cobrem: leitura e validação, limpeza, cada regra de cálculo, o banco, cada rota (sucesso e erros 403, 404, 409
e 422), o acesso sem login, a checagem de `Origin`, o cookie, a validade, os limites e o isolamento entre visitantes. Este
último percorre **todas as rotas**: uma rota nova sem entrada em `tests/test_espacos.py` faz a suíte falhar.

**CI (testes automáticos no GitHub):** a cada push, o GitHub Actions roda estes testes com Python 3.12 e um PostgreSQL 16
temporário ([`.github/workflows/testes.yml`](.github/workflows/testes.yml)); também dá para rodar à mão pela aba *Actions*,
depois que o arquivo estiver na branch principal. Ela não usa o `.env`, dados reais nem chave de IA, e cobre só o backend.

---

## 4. Arquitetura

Uma única aplicação, em camadas. Cada camada só fala com a de baixo.

```mermaid
flowchart TD
    C[Cliente: /docs ou frontend] -->|HTTP /api| R[rotas]
    R --> S[servicos]
    S --> RE[repositorios]
    S --> CA[calculo]
    S --> D[dados]
    RE --> DB[(PostgreSQL)]
    M[modelos] -.tabelas.-> RE
    E[esquemas] -.formato das respostas.-> R
```

| Camada (`backend/app/`) | Papel |
|---|---|
| `rotas/` | Recebe o pedido HTTP, chama **um** serviço e devolve a resposta. Sem regra de negócio. |
| `servicos/` | Junta as peças: carrega do banco, chama o cálculo, monta a resposta, controla a transação (`commit`/`rollback`). |
| `agente/` | Agente de IA: cliente do modelo, ferramentas, conferências e ciclo. Não fala com o banco. |
| `calculo/` | Funções **puras** de pandas com as regras (ABC, demanda, compras...). Não conhecem banco, arquivos nem HTTP. |
| `dados/` | Leitura dos CSVs, validação (reúne **todos** os erros) e limpeza (com alertas). |
| `repositorios/` | **Único** lugar que fala com o banco. |
| `modelos/` | Definição das tabelas (SQLAlchemy). |
| `esquemas/` | Formato de cada resposta e entrada (Pydantic). Garante que nunca saia `NaN` no JSON. |

Arquivos soltos: `main.py` (monta a aplicação, CORS e erros), `servidor.py` (sobe a API), `config.py` (lê o `.env`),
`banco.py` (conexão), `dependencias.py` (conexão com o banco em cada pedido), `erros_api.py` (formato de erro),
`documentacao.py` (textos do `/docs`).
Fora de `app/`: `scripts/` (comandos de terminal) e `tests/`.

**Por que o cálculo é separado do banco:** uma função pura recebe tabelas e devolve tabelas. Assim ela pode ser testada com
meia dúzia de linhas escritas à mão, conferida com lápis e papel, e rodar igual na API, nos scripts e nos testes.

**Por que os resultados não são salvos:** o que o app mostra sempre bate com os dados e os parâmetros **de agora**. Não há risco
de olhar um número velho depois de mudar um parâmetro, e não há tabela de resultados para manter em dia. O preço é recalcular a
cada chamada (com centenas de SKUs, pode levar alguns segundos, sobretudo no simulador). Além dos dados carregados, só o que as pessoas **decidem** é
gravado (parâmetros, campanhas, decisões do estoque parado e rodadas e rascunhos do agente), sempre por espaço.

---

## 5. Rotas da API

Todas têm o prefixo `/api` e **nenhuma exige login** (ver [Segurança](#8-segurança)). Os erros seguem sempre o formato `{"codigo", "mensagem", "detalhes"}`.

| Método e caminho | O que faz |
|---|---|
| `GET /api/situacao` | O que este visitante vê: dados, parâmetros, data de referência, última carga, o `espaco` (`expira_em`, `expirado`) e o `agente` (`configurado`, `liberado`). Sempre responde. |
| `DELETE /api/espaco` | Apaga tudo o que é deste visitante e o cookie. Responde `204`, mesmo sem espaço. |
| `POST /api/dados` | Recebe os 5 CSVs (campos `skus`, `vendas`, `estoque`, `compras`, `fornecedores`) e passa a usá-los **neste espaço**. Com qualquer erro, `422` com a situação dos 5 arquivos (`ok`, `com_erro`, `nao_conferido`) e nada é gravado. |
| `GET /api/parametros` | Parâmetros atuais. Sem nada gravado: `definidos: false`. |
| `PUT /api/parametros` | Grava os parâmetros e as campanhas (percentuais como fração: 0,12 = 12%). |
| `GET /api/visao-geral` | Capital em estoque dividido sem sobreposição (`skus_sem_leitura` conta os produtos sem leitura de estoque, fora da conta), estoque parado, rupturas, compras do grupo "agora" ainda não aprovadas (`ja_aprovadas` conta as demais) e SKUs no ponto de pedido. |
| `GET /api/compras-sugeridas` | Plano de 90 dias. Filtros: `fornecedor`, `categoria`, `classe`, `grupo` (`agora`, `proximas`, `fora_do_orcamento`). O filtro vale **depois** do orçamento. Cada sugestão informa `ja_aprovada`; `pedidos_aprovados_antes_da_mudanca` conta os aprovados que já não dá para ligar às sugestões. |
| `GET /api/compras-sugeridas/planilha` | Planilha `.xlsx` com o plano completo (sem filtros). |
| `GET /api/rupturas` | Venda perdida por ruptura. `periodo`: `90d` (padrão) ou `historico`; mesmos filtros de fornecedor, categoria e classe. |
| `GET /api/estoque-parado` | Itens parados e sem dados para avaliar. Filtros: `fornecedor`, `categoria`, `classe`, `motivo`, `decisao` (`para_decidir` ou `decididos`). |
| `PUT /api/estoque-parado/{sku}` | Grava a decisão (`pendente`, `em_analise` ou `decidido`) e uma observação. |
| `GET /api/skus` | Lista curta de todos os SKUs (a busca fica no frontend). |
| `GET /api/skus/{sku}` | Passo a passo do cálculo, situação do estoque, sugestões e série diária. `periodo`: `90d` (padrão) ou `historico`. |
| `GET /api/simulador` | Compara níveis de serviço. `nivel` opcional, como fração (por exemplo `0.975`). |
| `POST /api/agente/rodadas` | Com `{"confirmo_envio_ia": true}`, roda o agente de IA e devolve a rodada com os rascunhos. Uma por vez. |
| `GET /api/agente/rodadas/ultima` | Última rodada (passos, rascunhos, seguradas, recomendação, resumo e `aprovados_anteriores`: os pedidos aprovados em rodadas anteriores) ou `null`. |
| `PUT /api/agente/rascunhos/{id}` | `{"status": "aprovado"}` ou `"descartado"`. |
| `GET /api/agente/rascunhos/{id}/mensagem` | Texto do pedido para copiar. |

Códigos de erro mais comuns: `403 origem_nao_permitida`, `404 sku_nao_encontrado`,
`409 dados_nao_carregados`, `parametros_ausentes` ou `parametros_fora_dos_limites` (valor antigo que
impede o cálculo: corrija em Parâmetros), `413 arquivo_grande_demais`, `422 entrada_invalida` (e `arquivos_invalidos`
no envio de dados), `409 envio_em_andamento` ou `espaco_apagado`, `429 limite_rodadas_espaco` ou `limite_rodadas_total`, `503 limite_de_espacos`,
`500 erro_interno`. Toda resposta de `/api` sai com `Cache-Control: no-store`. A lista completa de campos de cada resposta está em `/docs`.

---

## 6. Regras de cálculo (resumo)

Fórmulas completas, exemplos numéricos e casos especiais estão em **[docs/calculos.md](docs/calculos.md)**.
As datas e os limites (90 dias, 180 dias, 30 dias válidos...) estão em `backend/app/calculo/constantes.py`.

| Regra | Em uma frase |
|---|---|
| **Classe ABC** | Ordena os SKUs pela receita dos últimos 180 dias: A até 80% do acumulado, B até 95%, C o resto (sem receita é C). |
| **Demanda** | Média diária de venda nos dias normais dos últimos 90 dias (fora ruptura, ajustes e campanhas), com desvio amostral. |
| **Prazo de entrega** | Média dos dias entre pedido e recebimento: do SKU se tem 5 pedidos recebidos ou mais, senão do fornecedor. |
| **Estoque de segurança** | `z × √(L·σd² + d²·σL²)`: folga contra vendas acima do normal e atrasos, conforme o nível de serviço da classe. |
| **Ponto de pedido** | `d × L + estoque de segurança`: abaixo disso, é hora de pedir. |
| **Ruptura** | Nos dias sem estoque, vendas perdidas = demanda média dos dias vizinhos menos o que vendeu. É estimativa. |
| **Estoque parado** | Descontinuado com estoque, sem venda há 90 dias ou mais, ou cobertura acima do limite; calcula excedente, custo anual e preço mínimo. |
| **Compras** | Simula 90 dias e, quando o estoque projetado chega ao ponto de pedido, sugere comprar o que cobre prazo, revisão e segurança. |
| **Orçamento** | Compra primeiro o que protege mais margem por real gasto, até o orçamento acabar. |
| **Simulador** | Para cada nível de serviço, calcula capital em segurança, custo anual e margem perdida, e compara com 90%. |

---

## 7. Limpeza dos dados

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
- `custo_unitario`, `preco_venda` ou `receita` com **mais de 4 casas decimais** (o banco guarda 4; zeros no fim são aceitos);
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

---

## 8. Segurança

**Não há login, por escolha de escopo:** o app abre direto. O que separa os visitantes é o [cookie do espaço](#11-um-espaço-por-visitante):
um não vê nem muda os dados do outro, mas quem tiver o cookie de alguém entra no espaço dessa pessoa. Em desenvolvimento
(`app.servidor`), a API sobe sempre em `127.0.0.1`; só a entrada do container (`app.producao`) aceita pedidos de fora.

**Para usar com dados reais em uma empresa, seria preciso acrescentar controle de acesso.**

O que a API faz hoje:

- **Origem:** em `POST`, `PUT` e `DELETE`, um cabeçalho `Origin` diferente do frontend e da própria API recebe `403`. Pedidos sem
  esse cabeçalho (terminal, `curl`) passam. O CORS aceita só `FRONTEND_URL`, sem credenciais.
- **Cookie:** `HttpOnly`, `SameSite=Lax`, `Secure` (`COOKIE_SECURE`), sem dados pessoais. O banco guarda só o SHA-256 do código.
- **Agente de IA:** é a única parte que envia algo para fora da máquina (ver [o que sai](#o-que-é-enviado-ao-modelo)).
- **Envio de arquivos:** cada CSV tem tamanho máximo (`MAX_UPLOAD_MB`).
- **Erros:** todos no mesmo formato; o `500` devolve só uma mensagem genérica, e o detalhe fica no log do servidor.

### Publicar (Railway)

O [`Dockerfile`](Dockerfile) monta uma imagem só: a API serve as telas e `/api` no mesmo endereço. O HTTPS é do Railway.

1. No mesmo projeto do app, crie o PostgreSQL.
2. No serviço do app, gere o domínio público (porta `8000`).
3. Crie as variáveis: `DATABASE_URL` (**segredo**; use a referência à URL interna do PostgreSQL), `FRONTEND_URL` (o
   domínio, com `https://`), `COOKIE_SECURE=true` e `PORT=8000`. Para o agente, `IA_BASE_URL`, `IA_MODELO`, `IA_CHAVE`
   (**segredo**) e `IA_PERMITIR_DADOS_PROPRIOS`. Os limites são opcionais.
4. Defina o healthcheck como `/api/saude` e mantenha **uma instância só**.

Os cálculos pesados rodam **um por vez** (`app/fila.py`), para a memória não somar; quem chega junto espera. A fila vale
dentro de um processo: com mais instâncias ou processos, ela não vale entre eles. O app foi medido com 1 GB.

### O que ainda falta

- **Controle de acesso e limite de pedidos:** sem eles, qualquer pessoa com o endereço envia dados e, com a IA liberada,
  gasta a cota.
- **Backup do banco** e plano de restauração.
- **Migração de tabelas:** se elas mudarem, o banco precisa ser recriado.

---

## 9. Decisões e limites

**Por que essas escolhas**

- **Uma aplicação só, sem filas nem microsserviços:** o volume (centenas de SKUs) cabe em um processo; menos peças, menos erros.
- **Banco PostgreSQL e tabelas criadas automaticamente** (`create_all`): simples de instalar. Não há migrações: se uma tabela existente
  ganhar uma coluna em uma versão futura, será preciso recriar o banco (`scripts.recriar_banco`) ou ajustá-lo à mão.
- **Cálculo em funções puras:** testável com poucas linhas e fácil de conferir (ver [Arquitetura](#4-arquitetura)).
- **Cálculo sempre refeito, nunca salvo** (o agente salva rascunhos, que são documentos): ver [Arquitetura](#4-arquitetura).
- **Sem login:** fora do escopo, para manter o app pequeno (ver [Segurança](#8-segurança)).

**O que são estimativas** (e não fatos)

- **Receita e margem perdidas:** supõem que a demanda do dia de ruptura seria a média dos dias vizinhos. Em campanha, fica subestimada.
- **Fator de campanha:** vem do comportamento do ano anterior; sem histórico, vale 1.
- **Plano de compras:** supõe que **todas** as sugestões serão compradas, e o orçamento é aplicado depois. Pedidos em aberto não
  consomem o orçamento.
- **Simulador:** supõe demanda e atrasos com distribuição normal, usa a demanda sem campanhas e mede só o capital do estoque de
  segurança. A margem perdida é para **comparar** cenários, não uma previsão. Não mistura "dentro do orçamento" (90 dias) com margem anual.
- **SKUs no ponto de pedido ou abaixo** (visão geral) usam o ponto de pedido fixo e podem diferir do grupo "agora" das compras,
  que considera campanhas e orçamento.

**Limites conhecidos**

- **SKU com barra (`/`)**: o envio aceita, mas a ficha do produto não abre e a decisão do estoque parado não é gravada,
  porque o código vai no endereço da API. Evite `/` no código do SKU.

**O que ficou de fora**

- **Login e controle de acesso** (o cookie só separa os espaços).
- **Docker** (a instalação é manual, como acima).
- **Filas e tarefas em segundo plano.**
- **Integração com ERP** (os dados entram por CSV).
- Cache e paginação (as listas vêm inteiras) e migrações de banco.

---

## 10. Agente de IA: rascunhos de pedidos

O agente prepara **rascunhos de pedidos de compra** para uma pessoa aprovar ou descartar. Não é um chat e **nada é
enviado a fornecedores**: aprovado, o rascunho vira um texto para copiar.

| Quem | Faz o quê |
|---|---|
| **Código** | Quantidades, datas, valores, orçamento, lote mínimo, antecipação e todas as conferências. |
| **Agente** | O que investigar, o que entra em cada pedido, o que antecipar ou segurar (e por quê), riscos e nível de serviço recomendado. |
| **Pessoa** | Aprova ou descarta. |

### Como ligar

Preencha `IA_MODELO` e `IA_CHAVE` no `.env`. O padrão de `IA_BASE_URL` é o Gemini; para o Groq, use
`https://api.groq.com/openai/v1` com um modelo e uma chave do Groq. O modelo precisa aceitar chamadas de ferramenta.
Sem essas variáveis o resto do app funciona igual.

Para experimentar sem banco e sem gravar nada, só com os dados fictícios:

```bash
python -m scripts.testar_agente --so-mostrar   # mostra a primeira mensagem; não chama ninguém
python -m scripts.testar_agente                # chama o modelo e mostra passos, chamadas e rascunhos
```

Pela API, o agente só envia dados à IA se **as duas** condições valerem:

1. quem publica o app ligou `IA_PERMITIR_DADOS_PROPRIOS=true`, depois de escolher um serviço de IA adequado aos dados
   (padrão: `false`, e a resposta é `409 dados_proprios_bloqueados`, mesmo com confirmação);
2. a pessoa confirmou naquele pedido, com `{"confirmo_envio_ia": true}` (senão, `409 confirmacao_necessaria`).

`GET /api/situacao` informa `agente.configurado` e `agente.liberado`, para a tela saber o que mostrar.

Use `POST /api/agente/rodadas`, depois as rotas de rascunho (ver [Rotas](#5-rotas-da-api)). As tabelas novas
(`rodadas_agente`, `rascunhos_pedido`, `itens_rascunho`, `uso_agente`, `travas`) são criadas quando a API sobe.

### O que é enviado ao modelo

Códigos de SKU e de fornecedor, classe, datas, números e códigos fixos do app (grupo, alerta, motivo). **Não** vão
marca, descrição, categoria, nome de fornecedor, nome de campanha, número de pedido (`po_id`) nem observações
digitadas. Os códigos vêm dos CSVs e o modelo é instruído a tratá-los como dado.

### Regras

- Cada sugestão tem um id estável, `SKU#ordem`. O agente não muda quantidade nem valor.
- Só entram sugestões dentro do orçamento, do fornecedor do rascunho, e que não estejam em outro rascunho nem aprovadas
  para os mesmos dados. A segunda compra de um SKU exige a primeira em um rascunho ou aprovada.
- Toda compra "agora" termina em um rascunho ou segurada com motivo.
- **Antecipação:** só entram compras "próximas" com data limite dentro do período de revisão, contado do primeiro dia.
  A data do pedido passa a ser o primeiro dia, a chegada é recalculada (data do pedido + prazo arredondado para cima) e
  a quantidade não muda. Custo de antecipar = valor × custo anual de manter estoque × dias antecipados ÷ 365.
- O pedido de antecipação ao fornecedor só vale se algum item chega depois de o estoque acabar. A mensagem pede a
  entrega antes dessa data ou, se ela não é posterior à data do pedido, "o quanto antes".
- Textos do agente não têm algarismos, a não ser em códigos de SKU e de fornecedor. Quantidades **por extenso não são
  detectadas**: o modelo só é instruído a não escrevê-las.
- Antes de concluir, o agente lê os cenários do simulador e **toma posição sobre o nível de serviço**: outro cenário, ou
  manter o atual, com um porquê que fale de caixa e de risco de falta. O app recusa a conclusão sem isso. A conferência
  do porquê é simples (procura palavras sobre as duas coisas); se o argumento é bom, quem julga é a pessoa.
- O agente recebe qual cenário o Simulador recomenda (maior ganho líquido). Se a posição dele for outra, a tela e o
  script mostram essa indicação em uma linha escrita pelo código, e as instruções pedem que ele explique a diferença.
  Das compras fora do orçamento, ele recebe só a contagem por motivo.
- **Fatos vêm do código.** O app monta os riscos verdadeiros de cada compra (chega depois da falta; folga de até 3
  dias; prazo que varia 30% ou mais da média; fornecedor com pedido atrasado; depende da compra anterior; mínimo de compra
  muito alto para a venda; pouco histórico). O agente só escolhe quais mostrar, pelo código. Também são escritos pelo app: a frase do
  principal risco (escolhido pelo agente), o aviso sobre compras fora do orçamento e a comparação em números entre a
  escolha do agente e a do Simulador. A tela e o script separam o que o app calculou do que a IA escreveu.
- Justificativas, motivos e resumo que dizem quando o estoque acaba são recusados (conferência por palavras, que não
  pega todas as formas).
- O agente recebe qual cenário o Simulador recomenda (maior ganho líquido) e, das compras fora do orçamento, só a
  contagem por motivo.
- No máximo **6 chamadas** ao modelo por rodada (a nova tentativa após falha temporária conta). Se acabarem, a rodada
  fica `incompleta`. Os rascunhos já montados são gravados para revisão e substituem só os pendentes que repetem alguma
  compra deles; sem rascunho montado, nada muda. Outros erros do provedor no meio da rodada não gravam nada.
- **Limites** nas últimas 24 horas: `IA_RODADAS_POR_ESPACO_DIA` e `IA_RODADAS_POR_DIA` (`429`). Só conta a rodada que
  chegou a chamar o modelo, mesmo que depois falhe.
- **Uma rodada por vez em cada espaço**, marcada no banco (vale entre processos). A marca vence 5 minutos após a última chamada.
  Durante a rodada também não se aprova nem descarta.
- Uma rodada concluída substitui os rascunhos ainda não aprovados. Um aprovado pode ser descartado (desfazer), a não
  ser que outra compra aprovada do mesmo SKU dependa dele.
- Um pedido aprovado continua guardado depois de uma nova rodada: vem em `aprovados_anteriores`, do mais recente para o
  mais antigo. Com os mesmos dados e parâmetros, as compras dele aparecem como **já aprovadas** em Compras, na ficha, na
  Visão geral e na planilha. Se algo mudou, não há como ligá-lo às novas sugestões, e a tela Compras avisa.
- Se os dados ou parâmetros mudam: durante a rodada, `409 dados_mudaram_durante_rodada` e nada é gravado; depois dela,
  `409 rascunho_desatualizado`.

Erros do provedor: `503 ia_nao_configurada`, `429 ia_limite_atingido`, `502 ia_indisponivel`. Nesses casos nenhuma rodada nem
rascunho é gravado (mas, se o modelo foi chamado, a rodada conta no limite).

---

## 11. Um espaço por visitante

- **Sem cookie:** não há dados. Só ler não grava nada.
- **Primeira mudança** (parâmetros ou envio de CSVs): o app cria o espaço e grava o cookie `espaco`. Pedido recusado não
  cria nada.
- **Enviar CSVs:** cria um conjunto novo e apaga o anterior do espaço na mesma transação; com erro, nada muda. Parâmetros e
  decisões continuam, e os rascunhos não aprovados ficam desatualizados. Um envio por vez em cada espaço
  (`409 envio_em_andamento`).
- **Validade:** `ESPACO_HORAS` desde o último uso (gravado no máximo a cada 5 minutos). Cookie inválido ou vencido vale como
  nenhum, sem erro. Os vencidos são apagados quando alguém cria um espaço ou envia dados (não há agendador).
- **Lotação:** até `LIMITE_ESPACOS_COM_DADOS` espaços com CSVs; depois, `503 limite_de_espacos`. Ninguém ativo é apagado.
- **Apagar:** `DELETE /api/espaco` apaga dados, parâmetros, decisões, rascunhos e o cookie. Fica só a contagem de rodadas do
  agente (número do espaço e hora, por 24 horas), para o limite total. Durante um envio ou uma rodada, responde `409`.

**No banco:** `conjuntos_dados` e `espacos` (hash do cookie, conjunto em uso, criação, último uso). As tabelas de dados e
`ultima_carga` têm `conjunto_id`; parâmetros, campanhas, decisões e agente têm `espaco_id`. Só os `repositorios/` filtram
por esses campos, e eles são argumentos obrigatórios.

**Tamanho de referência:** 500 SKUs e 366 mil linhas levaram cerca de 16 s para enviar e ocupam cerca de 37 MB.
