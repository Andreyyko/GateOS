FROM python:3.12-slim-bookworm

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/apps/api:/app/packages/protocol

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY packages/protocol /app/packages/protocol
COPY apps/api/requirements.txt /app/apps/api/requirements.txt

RUN pip install --upgrade pip \
    && pip install -e /app/packages/protocol \
    && pip install -r /app/apps/api/requirements.txt

COPY apps/api /app/apps/api

WORKDIR /app/apps/api

RUN chmod +x /app/apps/api/scripts/entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/app/apps/api/scripts/entrypoint.sh"]
