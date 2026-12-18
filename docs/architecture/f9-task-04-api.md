# F9 Task 04 · Persistent Experiment Draft API

Foundation commit e43d15e · branch feature/f9-task-04-experiment-api · migration f90003

## Scope and entry points

The [v1 reference](../api/experiment-v1.md) contains example JSON and error codes. The [router](../../backend/app/api/v1/endpoints/experiments.py) exposes POST and GET on /api/v1/experiments and GET and PUT on /api/v1/experiments/{id}. The [application service](../../backend/app/modules/experiments/service.py) owns the transaction for each call. It uses the existing request session, v1 Pydantic models, development_engineer lookup and Task 03 mappings. No dependency, database schema, wire schema or frontend change was needed.

Use the [development setup](f9-task-03-persistence.md#local-development-identity) before serving requests. All four operations require a configured, existing local engineer. The server chooses the creator and revision author. It rejects client-supplied identity and state fields. The deployment must remain local because callers share one actor and can read and replace all Drafts. This mechanism provides no authentication or resource authorization.

## Read and write behavior

- POST flushes a manual parent to obtain its UUID, then appends schema:experiment@1 revision 1. The deferred current-version foreign key is checked at commit. Successful creation returns 201 with a relative Location and the full resource.
- Both GET operations join the parent and current revision on the composite key in one query. The collection returns a bounded array, default 25 and maximum 100. Offset pagination orders by creation time and UUID descending. Concurrent insertions can shift page boundaries.
- PUT combines an optimistic client precondition with a PostgreSQL row lock. Under default READ COMMITTED isolation a waiting writer checks the committed version after acquiring the lock. Stale input returns 409 before comparing content. Equal content at the current version returns 200 unchanged. Equality ignores object key order and preserves array order. A changed specification is a complete replacement at expected version plus one.
- The database trigger derives the digest, advances the parent, materializes scenario references and writes SPECIFICATION_RECORDED. The service refreshes the parent before constructing its response. No application code updates or deletes old snapshots. The response DTO is constructed inside the transaction. Commit completes before the service returns. Exceptions roll back the session transaction, including trigger effects.
- The HTTP adapter maps missing records to 404, invalid request data to 422, stale revisions to 409 and unavailable development identity or storage to 503. Database details stay out of responses. The shared validation handler emits only field locations, error types and messages to avoid echoing submitted payloads or serializing Python exception objects.

## Verification

Tests used backend/.venv with TWINLAB_POSTGRES_TESTS=1 and the guarded twinlab_test database. The shared fixture verifies both the actual database and migration heads. The [HTTP tests](../../backend/tests/test_experiment_api.py) use TestClient and unique development identities. They exercise real commits across requests, concurrent writers, response shape, immutable history, scenario references, audit counts, missing and disabled identities and a simulated storage exception after trigger execution. The latter checks that neither the revision nor its related writes survive. The suite leaves committed test records in twinlab_test. No destructive cleanup runs.

| Check | Result |
| --- | --- |
| API tests | 11 passed, including 8 PostgreSQL cases and 3 database-independent checks |
| Existing PostgreSQL integration module | 15 passed |
| Full backend suite including both modules | 103 passed, 0 skipped |
| Ruff | Passed |
| Alembic current and check | f90003 at head, no new upgrade operations |

The tests used PostgreSQL, with no SQLite fallback. Frontend checks were outside this backend-only change.

## Boundaries and next decision

Only DRAFT storage is enabled. Structural wire validation does not establish simulator compatibility, engineer approval or execution authority. No history route, deletion, agent handoff or live UI was added. A suitable next task is isolated Registry and Studio integration using the generated wire types, explicit development-mode selection and 409 reconciliation. Keep unsupported workspace features on their existing demo paths and never submit demo identifiers to the Draft API.
