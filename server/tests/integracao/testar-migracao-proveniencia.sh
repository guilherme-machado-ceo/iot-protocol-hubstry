#!/usr/bin/env bash
# Testa a migração 20261226120000_live_proveniencia num banco DESCARTÁVEL já
# povoado, com referências válidas, órfãs e nulas, e depois a recuperação descrita
# em docs/deploy/recuperacao-proveniencia.md.
#
# Uso: PGURL_ADMIN=postgresql://ci:ci@localhost:5432/postgres <este script>
# Cria e apaga o banco nautam_migracao_teste. Só aceita servidor local.
set -euo pipefail
: "${PGURL_ADMIN:?informe a URL de um PostgreSQL local descartável}"
[[ "$PGURL_ADMIN" =~ (@|//)(localhost|127\.0\.0\.1)(:|/) ]] || { echo "recusado: só servidor local" >&2; exit 2; }

PASTA="$(cd "$(dirname "$0")/../../prisma/migrations" && pwd)"
NOVA=20261226120000_live_proveniencia
BANCO=nautam_migracao_teste
URL="${PGURL_ADMIN%/*}/$BANCO"
q() { psql -X -q -v ON_ERROR_STOP=1 -At "$URL" "$@"; }
admin() { psql -X -q -v ON_ERROR_STOP=1 "$PGURL_ADMIN" -c "$1"; }
limpar() { admin "DROP DATABASE IF EXISTS $BANCO" 2>/dev/null || true; rm -rf "$TMP"; }
igual() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "ERRO $1: esperado '$2', veio '$3'"; exit 1; }; }
TMP=$(mktemp -d); trap limpar EXIT

admin "DROP DATABASE IF EXISTS $BANCO"; admin "CREATE DATABASE $BANCO"
for m in "$PASTA"/*/; do
  [ "$(basename "$m")" \< "$NOVA" ] && q -f "$m/migration.sql"
done

q <<'SQL'
INSERT INTO "LiveRun" ("slotUtc", status, sources)
  SELECT timestamp '2026-11-03' + i * interval '5 min', 'succeeded', '{ons}' FROM generate_series(1, 2000) i;
-- 1.800 válidas, 150 órfãs e 50 já nulas
INSERT INTO "LiveObservation" (provider, "stationRef", "sensorRef", parameter, value, unit, "observedAt", "firstRunId", "licenseName", "licenseUrl", attribution, "sourceUrl")
  SELECT 'ons', 'SIN', 's', 'carga', i, 'MWmed', timestamp '2026-11-03' + i * interval '1 min',
         CASE WHEN i <= 1800 THEN i WHEN i <= 1950 THEN 900000 + i END, 'l', 'u', 'a', 's'
  FROM generate_series(1, 2000) i;
SQL
SEM_REF='SELECT md5(string_agg((to_jsonb(o) - '"'firstRunId'"')::text, '"','"' ORDER BY id)) FROM "LiveObservation" o'
COM_REF='SELECT md5(string_agg(to_jsonb(o)::text, '"','"' ORDER BY id)) FROM "LiveObservation" o'
ORFAS='SELECT count(*) FROM "LiveObservation" o WHERE "firstRunId" IS NOT NULL AND NOT EXISTS (SELECT 1 FROM "LiveRun" r WHERE r.id = o."firstRunId")'
antes_sem=$(q -c "$SEM_REF"); antes_com=$(q -c "$COM_REF")
igual "base de teste tem 150 referências órfãs" 150 "$(q -c "$ORFAS")"

# Cópia anterior à migração: faz o papel do snapshot.
q -c "\\copy (SELECT id, \"firstRunId\" FROM \"LiveObservation\" WHERE \"firstRunId\" IS NOT NULL) TO '$TMP/antes.csv' CSV"

q --single-transaction -f "$PASTA/$NOVA/migration.sql"
igual "nenhuma leitura apagada" 2000 "$(q -c 'SELECT count(*) FROM "LiveObservation"')"
igual "nenhum outro campo alterado" "$antes_sem" "$(q -c "$SEM_REF")"
igual "referências válidas preservadas" 1800 "$(q -c 'SELECT count(*) FROM "LiveObservation" WHERE "firstRunId" = value')"
igual "órfãs passaram a nulas" 200 "$(q -c 'SELECT count(*) FROM "LiveObservation" WHERE "firstRunId" IS NULL')"
if q -c 'UPDATE "LiveObservation" SET "firstRunId" = 999999 WHERE id = 1' 2>/dev/null; then echo "ERRO referência órfã aceita"; exit 1; fi
echo "ok   referência órfã nova é recusada"
q -c 'DELETE FROM "LiveRun" WHERE id = 1'
igual "apagar execução anula a referência e mantém a leitura" "1|" "$(q -c 'SELECT value, "firstRunId" FROM "LiveObservation" WHERE value = 1')"

# Recuperação: sai a chave estrangeira e voltam os valores da cópia.
q <<SQL
BEGIN;
ALTER TABLE "LiveObservation" DROP CONSTRAINT "LiveObservation_firstRunId_fkey";
CREATE TEMP TABLE copia (id int PRIMARY KEY, run int NOT NULL);
\\copy copia FROM '$TMP/antes.csv' CSV
UPDATE "LiveObservation" o SET "firstRunId" = c.run FROM copia c WHERE c.id = o.id AND o."firstRunId" IS DISTINCT FROM c.run;
COMMIT;
SQL
igual "recuperação devolve a tabela idêntica à de antes" "$antes_com" "$(q -c "$COM_REF")"
echo "Migração e recuperação conferidas."
