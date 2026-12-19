# TwinLab AI

TwinLab AI is a modular engineering experimentation and simulation platform. Its initial
development focus is autonomous vehicle safety experimentation, while its architecture is
intended to support additional engineering domains.

The project is a **modular monolith**: one FastAPI application, one React frontend, and a
PostgreSQL database for local development. Simulator-specific software remains behind the
future Simulation Hub and is not required to run the foundation.

## Development status

Start with the [Engineering Agent handover](docs/engineering-agent-handover.md) for setup,
evidence, security findings and limitations. The [live assistant](http://localhost:5173/assistant)
and [live Registry](http://localhost:5173/experiments?mode=live) share the
[review API](docs/api/engineering-agent.md). Deterministic planning is the default.
Gemini requires explicit server and user opt-in. Human acceptance saves the exact reviewed
snapshot to the [versioned Draft API](docs/api/experiment-v1.md). Studio edits create revisions.
Other tools use demo data. Simulation execution and production authentication remain out of scope.

## Repository structure

```text
backend/                 FastAPI application, configuration, migrations, and tests
engineering-explorer/    Independent research UI and API, separate from F9
contracts/
  api/v1/                Versioned HTTP and provisional resource JSON Schemas
  simulation/v1/         Simulator-independent message JSON Schemas
docs/
  api/                   Frontend/backend HTTP interface
  architecture/          Architecture, risks, and deferred decisions
  decisions/             Architecture decision records
  development/           Coding conventions and developer workflow
  integrations/          Future Simulation Hub integration boundary
frontend/                React, TypeScript, Vite, Tailwind CSS, and React Router
infrastructure/          Infrastructure-related configuration
scripts/                 Developer and automation helpers
tests/                   Cross-project test assets
.github/workflows/       Automated CI
docker-compose.yml       Local frontend, backend, and PostgreSQL services
```

## Run locally

Prerequisites: Docker with the Compose plugin. The frontend baseline is Node.js 24 LTS and the
backend baseline is Python 3.12 for development outside Docker.

For a new setup, copy `.env.example` to `.env` and set POSTGRES_PASSWORD locally.
For an existing volume, retain its actual role password. See the
[PostgreSQL setup and test guide](docs/architecture/postgres-local-development.md).

From the repository root:

```powershell
docker compose up --build -d
docker compose ps
```

For live drafts, migrate the intended development database to `f900063`, provision a
[local engineer](docs/architecture/f9-task-03-persistence.md#local-development-identity)
and restart the backend with the resulting ID. The shared development identity requires
a trusted local environment. The [native setup](docs/engineering-agent-handover.md)
also supports Windows with PostgreSQL 17 in WSL2 on port 15432.

Open:

- Frontend: <http://localhost:5173>
- Backend health: <http://localhost:8000/api/v1/health>
- Backend readiness: <http://localhost:8000/api/v1/health/ready>
- FastAPI OpenAPI documentation: <http://localhost:8000/docs>
- PostgreSQL: `127.0.0.1:55432` on the host, `db:5432` inside Compose

Stop the services without removing the persistent database volume:

```powershell
docker compose down
```

## Quality checks

Backend, from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest
```

Frontend, from `frontend/`:

```powershell
npm ci
npm test
node tests/run-tests.mjs
npm run lint
npm run build
```

Compose configuration is checked with `docker compose config --quiet`. GitHub Actions runs
these checks on pushes and pull requests.

## Contracts and documentation

- [Contract index](contracts/README.md)
- [Frontend/backend API interface](docs/api/frontend-backend.md)
- [Simulation Hub integration boundary](docs/integrations/simulation-hub.md)
- [Architecture overview](docs/architecture/overview.md)
- [Known risks and deferred decisions](docs/architecture/risks-and-deferred-decisions.md)
- [Development workflow and conventions](docs/development/workflow.md)
- [ADR-001: Initial architecture](docs/decisions/ADR-001-initial-architecture.md)

The provisional schemas are versioned and validated in backend tests. Any domain, lifecycle,
security, or simulator transport decisions remain subject to future engineering review.
