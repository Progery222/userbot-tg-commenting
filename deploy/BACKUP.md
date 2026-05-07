# Backup & disaster recovery

## What is backed up

| Asset | Frequency | Tooling |
|---|---|---|
| Postgres `userbot_stand` | daily 02:00 UTC | `pg_dump` → optional S3 (see `deploy/k8s/backup-cron.yaml`) |
| `SESSION_ENCRYPTION_KEY` | on rotation | external secret manager (Vault, AWS Secrets Manager, sealed-secrets) — **never** in git or pg_dump |
| `ADMIN_TOKEN` & operator passwords (Argon2-hashed) | covered by pg_dump | rotate on compromise |
| Telethon session blobs (encrypted with `SESSION_ENCRYPTION_KEY`) | covered by pg_dump | useless without the encryption key |

## Why the encryption key is special

Postgres holds **encrypted** session blobs only — restoring a dump on a fresh
cluster without the original `SESSION_ENCRYPTION_KEY` makes every account
session unrecoverable. Treat the key as the most sensitive secret in the
project.

## Restore drill (staging)

```bash
# 1. Provision a fresh PG cluster.
# 2. Pull the dump from S3 (or local backup directory).
aws s3 cp s3://your-bucket/postgres/userbot_stand/20260605T020000Z.sql.gz /tmp/dump.sql.gz

# 3. Restore.
PGHOST=staging-pg PGUSER=userbot PGPASSWORD=... PGDATABASE=userbot_stand \
  scripts/restore_postgres.sh /tmp/dump.sql.gz

# 4. Provide the SAME SESSION_ENCRYPTION_KEY to the staging API/workers.
#    Without it, all `account_sessions.session_blob` rows decrypt to garbage
#    and Telethon will reject the sessions.
```

## Local cron (no Kubernetes)

```bash
# /etc/cron.d/userbot-pg-backup
0 2 * * * userbot \
  PGHOST=127.0.0.1 PGPORT=5433 PGUSER=userbot PGPASSWORD=userbot \
  PGDATABASE=userbot_stand BACKUP_DIR=/var/backups/userbot \
  /opt/userbot-tg-commenting/scripts/backup_postgres.sh
```

## Verification

After every restore drill, confirm:

1. `SELECT count(*) FROM accounts;` matches the source.
2. `SELECT count(*) FROM semantic_memory_chunks WHERE embedding IS NOT NULL;`
   — `vector` extension must be installed on the target before restore.
3. `POST /auth/login` works with a known operator credential.
4. `POST /accounts/<id>/spambot-check` returns a non-error reply (proves
   session decryption + proxy chain still work end-to-end).
