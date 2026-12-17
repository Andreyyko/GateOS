FROM python:3.12-slim-bookworm

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/apps/simulator:/app/packages/protocol

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY packages/protocol /app/packages/protocol
COPY apps/simulator/requirements.txt /app/apps/simulator/requirements.txt

RUN pip install --upgrade pip \
    && pip install -e /app/packages/protocol \
    && pip install -r /app/apps/simulator/requirements.txt

COPY apps/simulator /app/apps/simulator

WORKDIR /app/apps/simulator

EXPOSE 8100

CMD ["python", "-m", "gateos_simulator.main"]
