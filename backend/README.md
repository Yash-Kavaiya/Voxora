# Voxora Backend

FastAPI backend for the Voxora outbound voice AI platform.

## Local development (SQLite — no PostgreSQL)

```bash
cd backend

# Install
pip install -e . aiosqlite

# Create SQLite DB + demo seed data
python scripts/dev_bootstrap.py --reset

# Run API
uvicorn voxora.main:app --host 0.0.0.0 --port 8000 --reload
```

Default database file: `backend/voxora_dev.db`

Environment variable:

```bash
DATABASE_URL=sqlite+aiosqlite:///./voxora_dev.db
```

## Migrations

Alembic targets the same `DATABASE_URL` (SQLite by default):

```bash
alembic upgrade head
```

For a fresh dev database with sample calls, prefer `python scripts/dev_bootstrap.py --reset`.

## Tests

```bash
pytest tests/unit -v
```
