# Frontend/backend API interface

## Current interface

The backend is the source of truth for API behavior. The versioned prefix defaults to
`/api/v1`; local browser access uses `http://localhost:8000/api/v1`. The frontend reads the
base URL from `VITE_API_BASE_URL` in its centralized API service.

| Method | Path | Success | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | `200` | Confirms the API process responds. |
| `GET` | `/api/v1/health/ready` | `200` or `503` | Confirms database connectivity. |

Response shapes are captured in `contracts/api/v1/health.schema.json` and
`contracts/api/v1/readiness.schema.json`. FastAPI publishes the current OpenAPI document at
`/openapi.json` and interactive docs at `/docs`.

The backend currently implements no Experiment, Scenario, Run, or Telemetry endpoints. Their
schemas describe payloads only. [Experiment v1](experiment-v1.md) defines Draft request
and persisted response shapes ahead of any HTTP implementation.

## Request and response conventions

- Use JSON for future resource requests and responses.
- Keep application endpoints under the versioned API prefix.
- Resource schema identifiers and endpoint major versions must change together for breaking
  contract changes.
- Preserve the current health response shape unless a deliberate versioned change is approved.
- CORS origins come from backend environment configuration. Local development allows
  `http://localhost:5173`; browser clients should use the configured public backend URL, not a
  Docker-only service name.

Current handled error responses use `{ "status": "http_error", "detail": ... }` for HTTP
errors and `{ "status": "validation_error", "detail": [...] }` for request validation errors.
Authentication, authorization, pagination, resource CRUD, and a general error taxonomy have
not been designed.

## Provisional resource contracts

`scenario.schema.json`, `run.schema.json`, and
`telemetry-batch.schema.json` describe an initial shared vocabulary. They intentionally do not
create database models or constrain API route shape. Lifecycle values, required fields,
relationships, naming, units, and metadata rules require product and engineering review
before implementation.

Unknown top-level properties are rejected by these schemas. Optional `extensions` objects are
the provisional compatibility point for namespaced additions; extension governance remains
open.
