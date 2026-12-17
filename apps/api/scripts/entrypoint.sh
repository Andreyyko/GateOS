#!/bin/sh
set -e

echo "Running Alembic migrations..."
alembic upgrade head

if [ "${RUN_SEED:-true}" = "true" ]; then
  echo "Seeding database (idempotent)..."
  python -m app.db.seed || echo "Seed skipped or failed (non-fatal for boot)"
fi

echo "Starting API..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
