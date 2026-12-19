# TwinLab AI Backend

The Python 3.12 FastAPI application serves the [Engineering Agent](../docs/api/engineering-agent.md)
and versioned Experiment drafts. See the [handover](../docs/engineering-agent-handover.md)
for LangGraph, verified evidence and local startup.

## Local setup

The backend requires Python 3.12.

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -e ".[test]"
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Use the repository root `.env` for local PostgreSQL settings. An explicit `DATABASE_URL`
overrides individual connection fields. See the [local PostgreSQL guide](../docs/architecture/postgres-local-development.md)
for connection checks, migration safety and opt-in tests.

Before live use, verify the database, apply Alembic through `f900063` and configure
`APP_ENV=development` with an existing `DEVELOPMENT_ENGINEER_ID`. This shared actor
provides no production authentication or per-person authorization. Keep the API local.
Use only `twinlab_test` for integration tests.

Gemini is disabled by default. Only the server reads `GOOGLE_API_KEY`,
`F9_GEMINI_ENABLED` and `F9_GEMINI_MODEL` (default `gemini-3.1-flash-lite`).
Use private backend configuration and restart after changes. The capabilities endpoint
checks configuration without contacting Google. Provider generation ends before receipt
registration. Acceptance verifies the stored snapshot without invoking either planner.
