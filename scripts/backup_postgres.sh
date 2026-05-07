#!/usr/bin/env bash
# Daily Postgres backup. Designed to be run from cron or a k8s CronJob.
#
# Required env:
#   PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE
# Optional env:
#   BACKUP_DIR        — local destination (default /backups)
#   BACKUP_RETENTION  — keep N daily files, older are pruned (default 14)
#   S3_BUCKET         — if set, the dump is uploaded with `aws s3 cp` and the
#                       local file is deleted. Requires `aws` CLI in the image.
#
# A successful run prints the final artifact path. Non-zero exit on failure.
set -euo pipefail

: "${PGHOST:?PGHOST is required}"
: "${PGUSER:?PGUSER is required}"
: "${PGDATABASE:?PGDATABASE is required}"
PGPORT="${PGPORT:-5432}"
BACKUP_DIR="${BACKUP_DIR:-/backups}"
BACKUP_RETENTION="${BACKUP_RETENTION:-14}"

mkdir -p "$BACKUP_DIR"
TS="$(date -u +%Y%m%dT%H%M%SZ)"
FILE="$BACKUP_DIR/${PGDATABASE}-${TS}.sql.gz"

echo "→ pg_dump $PGUSER@$PGHOST:$PGPORT/$PGDATABASE → $FILE"
PGPASSWORD="${PGPASSWORD:-}" pg_dump \
  --host "$PGHOST" --port "$PGPORT" --username "$PGUSER" \
  --dbname "$PGDATABASE" --format=plain --no-owner --no-acl \
  | gzip -9 > "$FILE"

if [[ -n "${S3_BUCKET:-}" ]]; then
  KEY="postgres/${PGDATABASE}/${TS}.sql.gz"
  echo "→ aws s3 cp $FILE s3://$S3_BUCKET/$KEY"
  aws s3 cp "$FILE" "s3://$S3_BUCKET/$KEY"
  rm -f "$FILE"
  echo "OK s3://$S3_BUCKET/$KEY"
else
  # Local rotation
  find "$BACKUP_DIR" -maxdepth 1 -name "${PGDATABASE}-*.sql.gz" -type f \
    -printf '%T@ %p\n' \
    | sort -nr | tail -n +"$((BACKUP_RETENTION + 1))" \
    | awk '{print $2}' | xargs -r rm -v
  echo "OK $FILE"
fi
