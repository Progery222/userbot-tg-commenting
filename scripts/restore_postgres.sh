#!/usr/bin/env bash
# Restore Postgres from a gzipped pg_dump. Drops & recreates target db, intended
# for non-prod restore drills.
#
# Usage: PGHOST=... PGUSER=... PGPASSWORD=... PGDATABASE=... ./restore_postgres.sh /path/to/dump.sql.gz
set -euo pipefail

: "${PGHOST:?}"
: "${PGUSER:?}"
: "${PGDATABASE:?}"
PGPORT="${PGPORT:-5432}"
FILE="${1:?path to .sql.gz required}"

if [[ ! -s "$FILE" ]]; then
  echo "no such file: $FILE" >&2
  exit 1
fi

echo "→ recreating database $PGDATABASE"
PGPASSWORD="${PGPASSWORD:-}" psql --host "$PGHOST" --port "$PGPORT" --username "$PGUSER" \
  --dbname postgres -c "DROP DATABASE IF EXISTS $PGDATABASE;" \
  -c "CREATE DATABASE $PGDATABASE OWNER $PGUSER;"

echo "→ loading $FILE"
gunzip -c "$FILE" | PGPASSWORD="${PGPASSWORD:-}" psql \
  --host "$PGHOST" --port "$PGPORT" --username "$PGUSER" --dbname "$PGDATABASE"

echo "OK restored $PGDATABASE from $FILE"
