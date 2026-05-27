# ============================================================================
# Backend Dockerfile - Lightweight FastAPI (no ML frameworks)
# ML inference is delegated to ml-worker via HTTP.
# ============================================================================
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# System deps for asyncpg, bcrypt, healthcheck (curl), and Docker log viewer
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc \
        libpq-dev \
        curl \
        docker-cli \
    && rm -rf /var/lib/apt/lists/*

# ----- deps layer (cached) -----
COPY requirements.txt .
RUN pip install -r requirements.txt

# ----- app code -----
COPY . .

EXPOSE 8000

# uvicorn with reload trong dev (override ở compose), production thì --workers 4
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
