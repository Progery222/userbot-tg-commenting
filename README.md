# Userbot Commenting Stand

Internal monorepo for a Telegram userbot testing stand with:

- `backend`: FastAPI control plane, shared models, automation worker, Telegram worker
- `web-admin`: React/Vite single-admin dashboard
- `docker-compose.yml`: local stack with PostgreSQL, Redis, API, workers, and web UI
- `backend/alembic`: schema migration layer for the database

## Quick start

1. Copy `.env.example` to `.env`.
2. Fill in `ADMIN_TOKEN`, session encryption key, OpenAI key, and Telegram API credentials.
3. Install backend dependencies and apply the initial migration:

```powershell
cd backend
python -m pip install -e .[dev]
python -m alembic -c alembic.ini upgrade head
```

4. Start the stack:

```powershell
docker compose up --build
```

5. Open:

- API: `http://localhost:8000`
- Web admin: `http://localhost:5173`

## Current scope

- account/proxy/client-profile management
- real auth state tracking with code request, password-required, and authorized session persistence
- scenario and target management with linked discussion validation
- detected posts -> draft generation -> approval -> delayed publish queue
- listener reconciliation for connected accounts and active validated targets
- strict cooldown handling for `FloodWaitError`
- local test/prod environment split in config

## Notes

- Production actions are gated by `PRODUCTION_ACTIONS_ENABLED`.
- `web-admin` now covers account creation, profile editing, auth, proxy binding, target validation, scenario creation, dry-run post injection, and draft approval.
- `POST /posts` remains available for testing; `POST /dev/posts` is the dedicated dry-run route.
- Live Telegram auth/listeners still depend on your real API credentials, reachable proxies, and owned channels with a linked discussion group.
