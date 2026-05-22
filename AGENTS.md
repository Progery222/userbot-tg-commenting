# AGENTS.md — Userbot Commenting Stand

## Overview
Telegram userbot testing stand. Monorepo: Python FastAPI backend + React Vite frontend.

## Structure
```
.
├── backend/       # Python 3.12+ FastAPI, SQLAlchemy 2.0, Alembic, Telethon
│   └── AGENTS.md  # Backend-specific conventions
├── web-admin/     # React 19 + Vite + Tailwind v4 + shadcn/ui
│   └── AGENTS.md  # Frontend-specific conventions
├── deploy/        # K8s manifests, Docker Compose, Grafana/Prometheus
│   └── AGENTS.md  # Deploy-specific conventions
├── docker-compose.yml
└── .env.example
```

## Quick Start
```bash
# 1. Env
cp .env.example .env
# Fill in ADMIN_TOKEN, SESSION_ENCRYPTION_KEY, Telegram credentials

# 2. Backend
cd backend
python -m pip install -e ".[dev]"
python -m alembic -c alembic.ini upgrade head

# 3. Everything (Docker)
docker compose up --build
```

## Commands

### Backend (from `backend/`)
```bash
python -m userbot_stand.api.main          # API server
python -m userbot_stand.worker.telegram_worker  # Telegram listener
python -m userbot_stand.automation.worker       # Draft scheduler
ruff check . && ruff format .              # Lint + format
pytest tests/ -v                           # Tests
python -m alembic -c alembic.ini upgrade head   # Migrations
```

### Frontend (from `web-admin/`)
```bash
npm install
npm run dev     # http://localhost:5173
npm run build   # Production build
```

### Docker Compose
```bash
docker compose up --build          # Full stack
docker compose up -d --build web-admin   # Frontend only
```

## Key Architectural Facts

- **Auth flow:** Telethon sessions encrypted with `SESSION_ENCRYPTION_KEY`. States: `code_requested` → `password_required` → `authorized`.
- **Proxy binding:** Per-account via `proxy_id`. SOCKS5 and HTTP supported.
- **Scenarios:** Define `channel_ids` + `account_ids` + `reaction_count` + `publish_delay_seconds`.
- **Approval queue:** Detected posts → LLM draft → admin approval/rejection → delayed publish via Redis scheduler.
- **Cooldown handling:** `FloodWaitError` triggers backoff per-account; logged to `events` table.
- **Dry-run vs production:** `POST /dev/posts` is safe dry-run. `POST /posts` gated by `PRODUCTION_ACTIONS_ENABLED`.

## Env Vars (Critical)
Copy `.env.example` → `.env`. Key vars:
- `ADMIN_TOKEN` — `X-Admin-Token` header for all admin API calls
- `SESSION_ENCRYPTION_KEY` — 32+ bytes for session encryption
- `OPENAI_API_KEY` — LLM draft generation
- `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` — production Telegram
- `TELEGRAM_TEST_API_ID` / `TELEGRAM_TEST_API_HASH` — test DC
- `PRODUCTION_ACTIONS_ENABLED=false` — keep `false` for safe testing

## Gotchas
- Redis binds to host port `6379`. Stop local Redis before `docker compose up`.
- `web-admin` Docker container runs `npm install` on startup (named volume for `node_modules` avoids `lightningcss` platform issues).
- Backend tests use `pytest-asyncio` (async mode auto-enabled in `pyproject.toml`).
- All Alembic commands run from `backend/` directory.
