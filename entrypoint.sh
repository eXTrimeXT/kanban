#!/bin/sh
set -e

# База уже готова к этому моменту благодаря depends_on: service_healthy
# в docker-compose.yml. pg_isready здесь не нужен.

echo "[entrypoint] Applying Alembic migrations..."
alembic upgrade head

echo "[entrypoint] Starting application: $@"
exec "$@"