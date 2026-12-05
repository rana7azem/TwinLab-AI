# Development workflow and conventions

## Architecture and ownership

- Keep the backend a modular monolith. New capabilities belong under `backend/app/modules/`;
  shared infrastructure belongs under `backend/app/core/` or `backend/app/shared/`.
- Keep API transport concerns in `backend/app/api/` and delegate domain behavior to its
  owning module when such behavior is authorized.
- Keep route-specific frontend work under `frontend/src/features/`, shared UI under
  `frontend/src/components/`, and HTTP configuration in `frontend/src/services/`.
- Do not add simulator SDKs, AI agents, business endpoints, or database tables as part of
  foundation maintenance.

## Coding conventions

- Backend: Python 3.12, type annotations, Ruff, and pytest. Keep settings environment-driven;
  mock external services in unit tests unless integration testing is specifically intended.
- Frontend: Node.js 24 LTS, TypeScript, ESLint, React Router, and Tailwind CSS 4. Keep API
  URLs centralized and do not add a state-management dependency without a concrete need.
- API and integration payloads: JSON, explicit versions, stable correlation identifiers,
  UTC/RFC 3339 timestamps, and no credentials in payloads.
- Contracts: JSON Schema Draft 2020-12. Review schema changes with consumers, preserve
  optional extension points, and use a new major identifier for incompatible changes.
- Database: SQLAlchemy and Alembic. Add migrations only for approved domain changes; do not
  create placeholder tables or artificial migrations.

## Local workflow

### Full development environment

From the repository root:

```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f backend
```

Stop without deleting persisted database data:

```powershell
docker compose down
```

Do not use `docker compose down -v` for routine shutdown.

### Backend checks

From `backend/`, install the test extra once in a Python 3.12 virtual environment, then run:

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest
```

The tests include JSON Schema meta-validation and verify that current health responses match
their documented contracts.

### Frontend checks

From `frontend/`:

```powershell
npm ci
npm run lint
npm run build
```

Use `VITE_API_BASE_URL` for browser-accessible backend configuration. Docker service names are
for container-to-container calls and must not be used by browser code.

### Configuration checks

From the repository root:

```powershell
docker compose config --quiet
```

GitHub Actions runs backend Ruff/pytest, frontend lint/build, JSON Schema validation through
the backend test suite, and Compose configuration validation for pushes and pull requests.

## Change review

Keep changes scoped, document provisional decisions, and report checks that were not run.
External simulators and credentials are not required for CI. Do not treat successful
configuration validation as proof that remote simulator integration works.
