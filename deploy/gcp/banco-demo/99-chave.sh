#!/bin/sh
# Aplica as migrações em ordem e cadastra a chave de teste da execução.
# Só chegam aqui o prefixo, o SHA-256 e a validade da chave, nunca a chave.
set -eu
case "$CHAVE_PREFIXO" in *[!A-Za-z0-9]*|'') echo "CHAVE_PREFIXO inválido" >&2; exit 1;; esac
case "$CHAVE_SHA256" in *[!0-9a-f]*|'') echo "CHAVE_SHA256 inválido" >&2; exit 1;; esac
case "$CHAVE_EXPIRA" in *[!0-9TZ:-]*|'') echo "CHAVE_EXPIRA inválido" >&2; exit 1;; esac
q() { psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d "$POSTGRES_DB" "$@"; }
for f in /migrations/*/migration.sql; do q -f "$f"; done
q -c "INSERT INTO \"ApiKey\" (name, prefix, \"keyHash\", scopes, \"expiresAt\")
      VALUES ('portabilidade', '$CHAVE_PREFIXO', '$CHAVE_SHA256',
              ARRAY['devices:read','devices:write','harmonic:compute','harmonic:write'],
              '$CHAVE_EXPIRA'::timestamptz AT TIME ZONE 'UTC');"
