# --- Etapa 1: compila o front-end ---
FROM node:22-slim AS front
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- Etapa 2: backend + front compilado ---
FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY backend/pyproject.toml backend/uv.lock backend/
RUN cd backend && uv sync --frozen --no-dev
COPY backend/ backend/
COPY --from=front /app/frontend/dist frontend/dist
ENV PATH="/app/backend/.venv/bin:$PATH"
WORKDIR /app/backend
CMD ["sh", "-c", "alembic upgrade head && (python -m scripts.popular_dados_demo || true) && (python -m scripts.anexar_fotos_demo || true) && (python -m scripts.criar_admin --nome \"$ADMIN_NOME\" --email \"$ADMIN_EMAIL\" || true) && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
