# Decisão de estoque (backend)

Aplicativo que ajuda a decidir **o que fazer com o estoque** de um e-commerce de algumas centenas de SKUs,
ativos e descontinuados. Este repositório tem só o **backend** (uma API em Python). O frontend ainda **não existe**
(ver [Frontend](#frontend)).

Tudo o que o app mostra é **recalculado na hora** a partir dos dados carregados. Nenhum resultado é salvo no banco.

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

---

## 1. O que o app faz

O app lê arquivos CSV com cadastro, vendas, estoque e compras, e responde cinco perguntas:

1. **Quanto dinheiro está parado e em quê?** Capital em estoque, dividido entre giro normal, itens parados (por motivo)
   e itens que não deu para avaliar.
2. **Quanto se deixou de vender por falta de produto?** Venda perdida por ruptura (unidades, receita e margem), nos
   últimos 90 dias e em todo o histórico. É uma **estimativa**.
3. **O que comprar nos próximos 90 dias, quanto e quando, dentro do orçamento?** Sugestões de compra por SKU, com a
   data limite do pedido, a chegada prevista e o que cabe no orçamento.
4. **O que fazer com o estoque que não gira?** Lista de itens parados com ação sugerida (liquidar, ou pausar compras e
   avaliar promoção), preço mínimo e o custo anual de mantê-los. Cada item tem um status de decisão.
5. **Qual equilíbrio entre caixa e nível de serviço?** Um simulador compara níveis de serviço (90%, 95%, 98%, 99% e o dos
   parâmetros) mostrando capital, custo anual e margem protegida. Ele **informa**, não recomenda.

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
- Os parâmetros (orçamento, nível de serviço etc.) não vão em CSV: são gravados pela API (`PUT /api/parametros`) ou pelo
  arquivo `dados_exemplo/parametros.json`.

Para experimentar, há um conjunto **fictício** completo (30 SKUs, 18 meses até 2026-06-30). **Os CSVs não ficam no
repositório:** são criados em `dados_exemplo/` pelo script `scripts.gerar_exemplo` (ver [passo 4](#passo-4-dados-fictícios-opcional-para-experimentar)).

---

## 2. Como rodar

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
| `API_PORT` | porta da API (o endereço é sempre `127.0.0.1`) | `8000` |
| `MAX_UPLOAD_MB` | tamanho máximo de cada CSV enviado | `25` |

### Passo 4: dados fictícios (opcional, para experimentar)

```bash
python -m scripts.gerar_exemplo      # cria os CSVs e o parametros.json em dados_exemplo/
python -m scripts.carregar_exemplo   # carrega no banco (se faltar algum arquivo, gera antes)
```

> **Atenção:** este comando **substitui** todos os dados do banco `estoque` e também os **parâmetros e as campanhas**.
> Ele mostra o que será apagado e pede confirmação (digite `s`). Use `--sim` para pular a pergunta. Só rode em um banco
> em que isso não faça mal.

O gerador simula 30 produtos inventados, dia a dia, e inclui de propósito os casos que o app trata (ruptura, item parado,
compra em caixa, pedido em aberto, vendas repetidas, estoque negativo, dias sem leitura). Ele usa semente fixa e a versão do
`numpy` está fixada em `requirements.txt`, então os arquivos saem **sempre iguais**. Rodá-lo de novo sobrescreve os de
`dados_exemplo/`. Para gerar em outra pasta: `python -m scripts.gerar_exemplo CAMINHO_DA_PASTA`.
Para carregar uma pasta sua com os 5 CSVs (e, se houver, um `parametros.json`): `python -m scripts.carregar_dados CAMINHO_DA_PASTA`.
Esses scripts mostram só **quantidades e alertas**, nunca os valores dos dados.

### Passo 5: subir a API e testar em `/docs`

```bash
python -m app.servidor
```

O terminal mostra `API em http://127.0.0.1:8000/docs`. Abra esse endereço no navegador (página de documentação interativa).
O app abre direto: clique em **Try it out** e chame, por exemplo, `GET /api/situacao` e `GET /api/visao-geral`.

Se você ainda não enviou dados, as rotas de cálculo respondem **409** com o código `dados_nao_carregados`; sem parâmetros,
`parametros_ausentes`. Pela própria API, envie os 5 CSVs em `POST /api/dados` e os parâmetros em `PUT /api/parametros`.

**Para parar a API:** volte ao terminal onde ela roda e aperte `Ctrl + C`.

### Scripts de conferência

Para checar uma conta à mão, sem a API (adicione `--exemplo` para usar `dados_exemplo/` em vez do banco; se os arquivos não existirem, são gerados):

```bash
python -m scripts.ver_sku SKU-001 --exemplo        # demanda, prazo, estoque de segurança e ponto de pedido de um SKU
python -m scripts.ver_totais --exemplo             # totais de ruptura e de estoque parado (aceita um SKU)
python -m scripts.ver_compras --exemplo            # totais de compras (aceita um SKU: simulação dia a dia)
python -m scripts.ver_simulador --exemplo          # compara os níveis de serviço (aceita --nivel 97,5)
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

Os scripts (`carregar_exemplo`, `carregar_dados` etc.) usam o mesmo `.env`; com o banco fora do ar eles terminam com o mesmo
erro de conexão. Se o banco cair **depois** que a API subiu, quem chama recebe `500` com `"codigo": "erro_interno"` (sem detalhes)
e o detalhe fica só no terminal da API.

### Frontend

**O frontend ainda não existe.** Ele será um projeto separado, em uma pasta própria (por exemplo `frontend/`), e falará com a
API em `/api`. A API já aceita pedidos vindos de `FRONTEND_URL` (CORS). Nada do frontend foi implementado.

---

## 3. Como testar

Dentro de `backend/`, com o ambiente virtual ativado:

```bash
python -m pytest -q
```

Os testes usam **só dados fictícios** (gerados de novo em `dados_exemplo/` a cada execução) e rodam em um banco **separado**, `estoque_teste` (variável `DATABASE_URL_TESTE`).
O motivo: cada teste de banco **apaga e recria as tabelas** para começar do zero. Isso nunca pode acontecer no banco de uso.
Por isso o `conftest.py` tem travas e aborta a execução se:

- `DATABASE_URL_TESTE` for igual a `DATABASE_URL`;
- o nome do banco de testes não terminar em `_teste`.

Se `DATABASE_URL_TESTE` não estiver definida, os testes de banco são **ignorados** (os de cálculo puro continuam).
Os testes cobrem: leitura e validação, limpeza, cada regra de cálculo, o banco, cada rota (sucesso e erros 403, 404, 409
e 422), o acesso sem login e a checagem de `Origin`.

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
gravado (parâmetros, campanhas e decisões do estoque parado).

---

## 5. Rotas da API

Todas têm o prefixo `/api` e **nenhuma exige login** (ver [Segurança](#8-segurança)). Os erros seguem sempre o formato `{"codigo", "mensagem", "detalhes"}`.

| Método e caminho | O que faz |
|---|---|
| `GET /api/situacao` | O que já foi carregado: dados, parâmetros, data de referência, última carga (arquivos e ajustes automáticos). Sempre responde. |
| `POST /api/dados` | Recebe os 5 CSVs (campos `skus`, `vendas`, `estoque`, `compras`, `fornecedores`) e **substitui** os dados. Com qualquer erro, `422` com a situação dos 5 arquivos (`ok`, `com_erro`, `nao_conferido`) e nada é gravado. |
| `GET /api/parametros` | Parâmetros atuais. Sem nada gravado: `definidos: false`. |
| `PUT /api/parametros` | Grava os parâmetros e as campanhas (percentuais como fração: 0,12 = 12%). |
| `GET /api/visao-geral` | Capital em estoque dividido sem sobreposição, estoque parado, rupturas, compras do grupo "agora" e SKUs no ponto de pedido. |
| `GET /api/compras-sugeridas` | Plano de 90 dias. Filtros: `fornecedor`, `categoria`, `classe`, `grupo` (`agora`, `proximas`, `fora_do_orcamento`). O filtro vale **depois** do orçamento. |
| `GET /api/compras-sugeridas/planilha` | Planilha `.xlsx` com o plano completo (sem filtros). |
| `GET /api/rupturas` | Venda perdida por ruptura. `periodo`: `90d` (padrão) ou `historico`; mesmos filtros de fornecedor, categoria e classe. |
| `GET /api/estoque-parado` | Itens parados e não avaliados. Filtros: `fornecedor`, `categoria`, `classe`, `motivo`, `decisao` (`para_decidir` ou `decididos`). |
| `PUT /api/estoque-parado/{sku}` | Grava a decisão (`pendente`, `em_analise` ou `decidido`) e uma observação. |
| `GET /api/skus` | Lista curta de todos os SKUs (a busca fica no frontend). |
| `GET /api/skus/{sku}` | Passo a passo do cálculo, situação do estoque, sugestões e série diária. `periodo`: `90d` (padrão) ou `historico`. |
| `GET /api/simulador` | Compara níveis de serviço. `nivel` opcional, como fração (por exemplo `0.975`). |

Códigos de erro mais comuns: `403 origem_nao_permitida`, `404 sku_nao_encontrado`,
`409 dados_nao_carregados` ou `parametros_ausentes`, `413 arquivo_grande_demais`, `422 entrada_invalida` (e `arquivos_invalidos`
no envio de dados), `500 erro_interno`. A lista completa de campos de cada resposta está em `/docs`.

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
- SKU ou fornecedor que não está no cadastro; chave repetida; mesma data de venda ou estoque com valores diferentes;
- `data_recebimento` antes de `data_pedido`.

As mensagens de erro **nunca repetem o valor do dado**, só dizem onde está o problema.

**Por que valor desconhecido não vira zero:** zero é uma informação ("vendeu zero"); desconhecido é a falta dela. Um produto
que ficou em ruptura os 90 dias não *vende zero*: não dá para saber quanto venderia. Se isso virasse zero, o app diria que não
precisa comprar justamente o que está faltando. Por isso, demanda ou prazo desconhecidos ficam **vazios**, o SKU vai para a lista de
"não avaliados" e nunca entra nas compras com um número inventado.

---

## 8. Segurança

**Não há login, por escolha de escopo:** o app abre direto, e quem consegue acessar a API pode ver os dados, substituí-los
e mudar parâmetros e decisões. Por isso, por enquanto, ela **só roda localmente**: sobe sempre em `127.0.0.1` (não dá para
mudar por configuração). Qualquer pessoa ou programa com acesso a esta máquina consegue usá-la.

**Para usar com dados reais em uma empresa, seria preciso acrescentar controle de acesso.**

O que a API faz hoje:

- **Origem:** em `POST`, `PUT` e `DELETE`, um cabeçalho `Origin` diferente do frontend e da própria API recebe `403`. Pedidos sem
  esse cabeçalho (terminal, `curl`) passam. O CORS aceita só `FRONTEND_URL`.
- **Envio de arquivos:** cada CSV tem tamanho máximo (`MAX_UPLOAD_MB`).
- **Erros:** todos no mesmo formato; o `500` devolve só uma mensagem genérica, e o detalhe fica no log do servidor.

### O que falta antes de publicar na internet

Este app **não está pronto para a internet**. Antes disso, é preciso:

1. **Controle de acesso** (quem entra e o que cada pessoa pode fazer) e registro de quem mudou o quê.
2. **HTTPS**. O app não faz HTTPS sozinho: precisa de um servidor na frente (proxy reverso) e de um endereço público, que não
   fazem parte deste projeto.
3. **Backup do banco** e plano de restauração.
4. Decidir se `/docs` continua aberto.

---

## 9. Decisões e limites

**Por que essas escolhas**

- **Uma aplicação só, sem filas nem microsserviços:** o volume (centenas de SKUs) cabe em um processo; menos peças, menos erros.
- **Banco PostgreSQL e tabelas criadas automaticamente** (`create_all`): simples de instalar. Não há migrações: se uma tabela existente
  ganhar uma coluna em uma versão futura, será preciso ajustar o banco à mão.
- **Cálculo em funções puras:** testável com poucas linhas e fácil de conferir (ver [Arquitetura](#4-arquitetura)).
- **Tudo recalculado, nada salvo:** ver [Arquitetura](#4-arquitetura).
- **Sem login:** fora do escopo, para manter o app pequeno (ver [Segurança](#8-segurança)).

**O que são estimativas** (e não fatos)

- **Venda perdida:** supõe que a demanda do dia de ruptura seria a média dos dias vizinhos. Em campanha, fica subestimada.
- **Fator de campanha:** vem do comportamento do ano anterior; sem histórico, vale 1.
- **Plano de compras:** supõe que **todas** as sugestões serão compradas, e o orçamento é aplicado depois. Pedidos em aberto não
  consomem o orçamento.
- **Simulador:** supõe demanda e atrasos com distribuição normal, usa a demanda sem campanhas e mede só o capital do estoque de
  segurança. A margem perdida é para **comparar** cenários, não uma previsão. Não mistura "dentro do orçamento" (90 dias) com margem anual.
- **SKUs no ponto de pedido ou abaixo** (visão geral) usam o ponto de pedido fixo e podem diferir do grupo "agora" das compras,
  que considera campanhas e orçamento.

**O que ficou de fora**

- **Frontend** (ainda não existe).
- **Login e controle de acesso.**
- **Docker** (a instalação é manual, como acima).
- **Filas e tarefas em segundo plano.**
- **Integração com ERP** (os dados entram por CSV).
- Cache e paginação (as listas vêm inteiras) e migrações de banco.
