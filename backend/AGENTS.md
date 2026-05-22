# AGENTS.md — Backend

## Overview
Python 3.12+ FastAPI control plane with SQLAlchemy 2.0 (async), Alembic migrations, Telethon workers.

## Structure
```
src/userbot_stand/
├── api/           # FastAPI app entry (main.py), deps (DB session, admin auth)
├── db/            # SQLAlchemy models (models.py), async engine (session.py)
├── services/      # Business logic (control_plane.py, auth.py, queue.py, etc.)
├── telegram/      # Telethon client wrappers, device profiles, rate limiter
├── worker/        # Telegram listener worker (telegram_worker.py)
├── automation/    # Draft generation + publish scheduler (worker.py)
├── schemas/       # Pydantic request/response models
├── integrations/  # OpenAI client, Telegram gateway
└── repos/         # Repository layer (thin DB query wrappers)
```

## Key Patterns

### Async SQLAlchemy + Repository
- All DB access goes through `AsyncSession` injected via `DBSessionDep` (`api/deps.py`)
- Models use `Mapped[T] = mapped_column(...)` (SQLAlchemy 2.0 style)
- Enum columns use Python `enum.Enum` + SQLAlchemy `Enum` type
- `utcnow()` helper defined in `db/models.py`, not `datetime.utcnow()`

### Auth Flow (Telegram)
Account statuses flow: `new` → `auth_pending` → `connected` (or `error`/`revoked`)
- `POST /auth/start` → sends Telegram code
- `POST /auth/{id}/complete` → submits code or 2FA password
- Sessions encrypted at rest with `SESSION_ENCRYPTION_KEY`
- Device profiles (iOS/Android presets) in `telegram/device_profiles.py`

### Service Layer
- `services/control_plane.py` (~1300 lines) is the main business logic
- `services/auth.py` handles Telegram auth state machine
- `services/queue.py` manages Redis-backed publish scheduler
- HTTP 404 errors use `get_one_or_404()` helper in control_plane

### Testing
- `pytest-asyncio` with `asyncio_mode = "auto"` (in `pyproject.toml`)
- Tests in `backend/tests/` use async fixtures
- Run: `pytest tests/ -v` from `backend/` directory

### Migrations
- Always run from `backend/` directory
- `python -m alembic -c alembic.ini upgrade head`
- `python -m alembic -c alembic.ini revision --autogenerate -m "desc"`

## Gotchas
- `PRODUCTION_ACTIONS_ENABLED=false` gates all live Telegram actions (posts, reactions)
- `POST /dev/posts` is safe dry-run; `POST /posts` is gated
- Telethon sessions are encrypted; never log raw session strings
- All admin endpoints require `X-Admin-Token` header
- Cooldowns (`FloodWaitError`) tracked per-account in `flood_cooldowns` table
