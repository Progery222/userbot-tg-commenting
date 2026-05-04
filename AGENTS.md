# AGENTS.md — Userbot Commenting Stand

## Repo structure

Monorepo with two main packages:

- `backend/` — Python 3.12+ FastAPI control plane, Telegram worker, automation worker, Alembic migrations
- `web-admin/` — React 19 + Vite dashboard (shadcn/ui, Tailwind CSS v4, react-router-dom)

Infra: `docker-compose.yml` orchestrates PostgreSQL, Redis, API, workers, and web UI.

## Backend

### Setup
```bash
cd backend
python -m pip install -e ".[dev]"
python -m alembic -c alembic.ini upgrade head
```

### Run (local dev, without Docker)
```bash
# API server
python -m userbot_stand.api.main

# Telegram worker
python -m userbot_stand.worker.telegram_worker

# Automation worker
python -m userbot_stand.automation.worker
```

### Quality commands
```bash
# Lint + format
ruff check .
ruff format .

# Tests
pytest tests/ -v
```

### Key directories
- `src/userbot_stand/api/` — FastAPI routes and main app entrypoint
- `src/userbot_stand/db/` — SQLAlchemy models and async engine setup
- `src/userbot_stand/repos/` — Repository layer (DB queries)
- `src/userbot_stand/services/` — Business logic
- `src/userbot_stand/telegram/` — Telethon client wrappers, auth flows
- `src/userbot_stand/worker/` — Telegram listener worker
- `src/userbot_stand/automation/` — Draft generation, approval queue, publish scheduler
- `src/userbot_stand/schemas/` — Pydantic request/response schemas
- `alembic/` — Schema migrations (`alembic.ini` lives here)

### Env vars (required)
Copy `.env.example` → `.env` in repo root. Critical vars:
- `ADMIN_TOKEN` — bearer token for all admin API calls (sent as `X-Admin-Token` header)
- `SESSION_ENCRYPTION_KEY` — 32+ byte key for encrypting Telegram session strings
- `OPENAI_API_KEY` — used by automation worker for draft generation
- `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` — production Telegram credentials
- `TELEGRAM_TEST_API_ID` / `TELEGRAM_TEST_API_HASH` — test DC credentials
- `PRODUCTION_ACTIONS_ENABLED=false` — gate for live Telegram actions; keep `false` for safe testing

## Web-admin (frontend)

### Setup
```bash
cd web-admin
npm install
```

### Run
```bash
npm run dev      # Vite dev server on http://localhost:5173
npm run build    # Production build to dist/
npm run preview  # Preview production build
```

### Stack
- React 19 + TypeScript + Vite 7
- Tailwind CSS v4 (imported in `src/styles.css`, **not** a PostCSS plugin)
- shadcn/ui components in `src/components/ui/`
- react-router-dom v7 for routing
- lucide-react for icons

### Important patterns
- Global state via `AppProvider` (`src/components/app-provider.tsx`) — provides `data`, `loading`, `error`, `refresh`, `adminToken`
- API wrapper `apiFetch()` in `src/lib/api.ts` automatically injects `X-Admin-Token` header
- `useApp()` hook is the standard way to consume global state in pages
- All API calls go through `apiFetch<T>(path, opts)`; base URL is `VITE_API_BASE_URL` (default `http://localhost:8000`)

### Docker note
The `web-admin` service in `docker-compose.yml` mounts the host `./web-admin` directory into `/app` and runs `npm install && npm run dev` on startup. It also uses a **named volume** for `/app/node_modules` to avoid platform-native dependency conflicts (e.g. `lightningcss`).

## Docker Compose (full stack)

```bash
docker compose up --build
```

Services:
- `postgres` — PostgreSQL 16 (port 5432)
- `redis` — Redis 7 (port 6379)
- `api` — FastAPI (port 8000)
- `telegram-worker` — Telethon listener worker
- `automation-worker` — Draft generation / publish scheduler
- `web-admin` — Vite dev server (port 5173)

**Port conflict warning:** Redis binds to host port `6379`. If another Redis is already running locally, `docker compose up` will fail with "port already allocated". Stop the conflicting service first.

## Database migrations

Always use Alembic from the `backend/` directory:
```bash
cd backend
python -m alembic -c alembic.ini upgrade head   # apply all pending
python -m alembic -c alembic.ini revision --autogenerate -m "description"
```

## Testing

Backend tests use `pytest-asyncio` (async mode auto-enabled in `pyproject.toml`).

```bash
cd backend
pytest tests/ -v
```

## Key architectural facts

- **Account auth flow:** Telethon sessions are encrypted at rest with `SESSION_ENCRYPTION_KEY`. Auth states tracked: `code_requested` → `password_required` → `authorized`.
- **Proxy binding:** Proxies are assigned per-account via `proxy_id`. SOCKS5 and HTTP supported.
- **Scenarios:** Define `channel_ids` + `account_ids` + `reaction_count` + `publish_delay_seconds`.
- **Approval queue:** Detected posts → LLM draft → admin approval/rejection → delayed publish via Redis-backed scheduler.
- **Cooldown handling:** `FloodWaitError` triggers strict backoff per-account; events logged to `events` table.
- **Dry-run vs production:** `POST /dev/posts` is safe dry-run. `POST /posts` is gated by `PRODUCTION_ACTIONS_ENABLED`.
