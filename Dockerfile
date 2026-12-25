# VeriOps AI — Production Backend Dockerfile (Render / Koyeb / Railway / Azure)
FROM python:3.11-slim

WORKDIR /app

# Install uv for fast, deterministic dependency resolution
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Install Python dependencies first (better Docker layer caching)
COPY backend/pyproject.toml backend/uv.lock /app/backend/
WORKDIR /app/backend
RUN uv sync --frozen --no-dev --python 3.11

# Copy backend source & seed data (PDFs + eval_report.json)
COPY backend/app /app/backend/app
COPY backend/eval /app/backend/eval
COPY data /app/data

RUN mkdir -p /app/data/uploads

ENV PYTHONUNBUFFERED=1
ENV PORT=8000

EXPOSE 8000

CMD ["sh", "-c", "uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
