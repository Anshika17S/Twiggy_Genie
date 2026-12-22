# Twiggy Genie Backend

FastAPI + SQLAlchemy backend configured via `DATABASE_URL` in `backend/.env` (supports Postgres/Neon and SQLite).

## Setup, Seed, and Run (Windows Command Prompt)

From the repository root (`Twiggy_Genie`):

```bat
python -m venv backend\.venv
backend\.venv\Scripts\activate
pip install -r backend\requirements.txt
python backend\seed.py
uvicorn app.main:app --app-dir backend --reload
```

- `backend/.env` is loaded automatically relative to `backend/app/config.py`, so commands work from any directory.
- `postgresql://` and `postgres://` URLs (such as Neon) are converted automatically to `postgresql+psycopg://` while preserving query parameters like `sslmode`.
- `backend/seed.py` is idempotent: it keeps exact IDs from `data/restaurants.json` and `data/dishes.json`, bulk-inserts new rows, and skips rows already present.

## Endpoints

- `POST /api/auth/signup` — create an account (email + password, optional profile fields) and return `{"token": "..."}`
- `POST /api/auth/login` — verify email + password and return `{"token": "..."}`
- `GET /api/me` — return the authenticated user's profile (`Authorization: Bearer <token>`)
- `PUT /api/me` — update `address_text`, `lat`, `lng`, `city`, `diet`, `allergens`, `default_budget`
- `POST /api/eval/token` — body `{"diet", "allergens", "city", "budget"}`, creates a fresh user, returns `{"token": "..."}`
