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

Copy `../.env.example` to `.env` before starting locally, or set environment variables in the
process or container. Set `DATABASE_URL` to a PostgreSQL or other supported SQLAlchemy URL
before running the readiness endpoint. No database password is stored in source configuration.
