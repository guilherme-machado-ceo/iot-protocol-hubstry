#!/usr/bin/env bash
# Sobe API + banco descartável no runner, como no Cloud Run (rede compartilhada).
#   subir-referencia.sh <nome> <porta> <imagem da API> <imagem do banco>
set -euo pipefail
docker run -d --name "$1-banco" -p "$2:3001" -e POSTGRES_USER=nautam -e POSTGRES_DB=nautam \
  -e POSTGRES_HOST_AUTH_METHOD=trust -e CHAVE_PREFIXO -e CHAVE_SHA256 -e CHAVE_EXPIRA "$4" \
  postgres -c shared_buffers=32MB -c max_connections=20 -c fsync=off -c max_wal_size=64MB -c min_wal_size=32MB >/dev/null
for _ in $(seq 1 60); do docker exec "$1-banco" pg_isready -q -h 127.0.0.1 -U nautam && break; sleep 1; done
docker run -d --name "$1-api" --network "container:$1-banco" -e NODE_ENV=production -e CORS_ORIGIN \
  -e DATABASE_URL="postgresql://nautam@127.0.0.1:5432/nautam?schema=public" "$3" >/dev/null
for _ in $(seq 1 60); do curl -sf "http://localhost:$2/api/readyz" >/dev/null && exit 0; sleep 1; done
docker logs "$1-banco"; docker logs "$1-api"; exit 1
