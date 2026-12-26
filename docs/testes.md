# Testes

[Voltar ao README](../README.md)

## Testes do backend (pytest)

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
temporário ([`.github/workflows/testes.yml`](../.github/workflows/testes.yml)); também dá para rodar à mão pela aba *Actions*,
depois que o arquivo estiver na branch principal. Ela não usa o `.env`, dados reais nem chave de IA, e cobre só o backend.

## Testes de navegador (Playwright)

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
