# Rodar no computador

[Voltar ao README](../README.md)

## Com Docker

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

## Modo de desenvolvimento (sem Docker)

### Requisitos

- **Python 3.11 ou mais novo** (testado com 3.12).
- **PostgreSQL 16** (testado com 16.16).
- Um terminal. Os comandos abaixo valem para **macOS e Linux**; onde muda no **Windows**, está indicado.
- As bibliotecas e suas versões exatas estão em [`backend/requirements.txt`](../backend/requirements.txt).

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
| `IA_BASE_URL` | endereço do modelo, no formato da OpenAI ([agente](agente.md)) | Gemini |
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

Os testes de navegador estão em [testes.md](testes.md).
