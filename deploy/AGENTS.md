# AGENTS.md — Deploy

## Overview
K8s manifests + Docker Compose for local dev. Grafana + Prometheus for monitoring. Backup/restore scripts for Postgres.

## Structure
```
deploy/
├── k8s/              # Kubernetes manifests (13 files)
│   ├── api-deployment.yaml
│   ├── api.yaml
│   ├── telegram-worker.yaml
│   ├── automation-worker.yaml
│   ├── postgres.yaml
│   ├── redis.yaml
│   ├── ingress.yaml
│   ├── namespace.yaml
│   ├── configmap.yaml
│   ├── secret.example.yaml
│   ├── backup-cron.yaml
│   └── hpa-keda.yaml
├── grafana/
│   ├── dashboards/userbot-system.json
│   └── provisioning/
│       ├── dashboards/dashboards.yml
│       └── datasources/prometheus.yml
├── prometheus.yml
└── BACKUP.md

scripts/
├── backup_postgres.sh
└── restore_postgres.sh
```

## Key Patterns

### Docker Compose (Local Dev)
- `docker compose up --build` from repo root
- `web-admin` service: mounts host `./web-admin:/app` + named volume for `/app/node_modules`
- Command override: `sh -c "npm install && npm run dev"` (installs deps fresh on container start)
- Redis binds to host port `6379` — will fail if local Redis already running

### K8s Deployment
- `namespace.yaml` defines `userbot-stand` namespace
- `configmap.yaml` for non-secret env vars
- `secret.example.yaml` — copy to `secret.yaml` and fill real values
- Workers (telegram + automation) run as separate Deployments
- `hpa-keda.yaml` — horizontal pod autoscaling
- `ingress.yaml` — ingress rules for API and web-admin

### Monitoring
- Prometheus scrapes metrics from API (`api/metrics.py` exposes `/metrics`)
- Grafana dashboard provisioned from `grafana/dashboards/userbot-system.json`
- Datasource auto-configured via `provisioning/datasources/prometheus.yml`

### Backup
- `scripts/backup_postgres.sh` — dumps Postgres to file
- `scripts/restore_postgres.sh` — restores from dump
- `deploy/k8s/backup-cron.yaml` — CronJob for scheduled backups in K8s

## Gotchas
- `web-admin` Dockerfile uses `node:25-alpine` and `npm run dev` (not a production build)
- For production, build static files and serve via nginx (not included in manifests)
- `SECRET_KEY` and `SESSION_ENCRYPTION_KEY` must be 32+ bytes
- `.env` is not mounted into containers; Docker Compose uses `env_file:` and K8s uses Secrets
- `BACKUP.md` contains restore procedures — read before disaster
