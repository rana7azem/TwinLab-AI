# TwinLab AI Backend

This directory will contain the Python 3.12 FastAPI application.

The backend will use a modular monolith structure. Database models, Pydantic schemas, API
routes, and business logic will remain separated within modules and shared infrastructure.

## Local setup

The backend requires Python 3.12.

```bash
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -e ".[test]"
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Use the repository root `.env` for local PostgreSQL settings. An explicit `DATABASE_URL`
overrides individual connection fields. See the [local PostgreSQL guide](../docs/architecture/postgres-local-development.md)
for connection checks, migration safety and opt-in tests.
