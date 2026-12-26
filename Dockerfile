# Uma imagem só: monta o frontend e a API serve as telas e /api no mesmo endereço.
FROM node:24-slim AS telas
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/index.html frontend/env.d.ts frontend/vite.config.ts frontend/tsconfig*.json ./
COPY frontend/src ./src
RUN npm run build-only

FROM python:3.12-slim
# TZ: os horários sem fuso usam o relógio do servidor.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TZ=America/Sao_Paulo PASTA_TELAS=/app/telas PORT=8000
# Menos arenas de memória no glibc e limites pensados para 1 GB; dá para trocar pelas variáveis.
ENV MALLOC_ARENA_MAX=2 MAX_UPLOAD_MB=10 LIMITE_ESPACOS_COM_DADOS=5
WORKDIR /app
COPY backend/requirements.txt ./
RUN grep -v '^pytest' requirements.txt > producao.txt && pip install --no-cache-dir -r producao.txt \
    && rm requirements.txt producao.txt && useradd --system --no-create-home --uid 10001 app
COPY backend/app ./app
# Dados fictícios da demonstração (o único arquivo de docs/ que entra: ver .dockerignore)
COPY docs/exemplo/dados_ficticios.zip ./exemplo/
COPY --from=telas /frontend/dist ./telas
USER 10001
EXPOSE 8000
CMD ["python", "-m", "app.producao"]
