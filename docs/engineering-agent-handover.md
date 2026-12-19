# TwinLab AI Engineering Agent handover

Reviewed 19 December 2026 on `integration/f9-llm-engineering-agent` at `085cc3e`.
The live workflow ends at a versioned PostgreSQL Experiment draft. A human must accept
a proposal. Structural validation and acceptance provide no simulation results or
safety assurance. The local development actor does not authenticate a user or
provide production authorization. Keep the environment private.

## System and ownership

```mermaid
flowchart TD
  A["/assistant · current objective"] --> R["Shared React review and agentDraft service"]
  B["Live Registry · Draft with Engineering Agent"] --> R
  R --> C["GET capabilities · settings only"]
  R --> P["POST draft · resolve engineer and end transaction"]
  P --> U["LangGraph · understand_request"]
  U --> L["plan_experiment"]
  L --> D["Deterministic templates"]
  L --> G["Explicit server-enabled Gemini · structured tool output"]
  D --> V["validate_plan · Pydantic and deterministic checks"]
  G --> V
  V --> M["prepare_mock_scenario · in memory"]
  M --> X["Parameter registry and ExperimentDraft v1"]
  X --> S[("Receipt · owner, snapshot, digest, planner, model, time")]
  S --> H{"Engineer review"}
  H -->|Reject| Z["Dismiss locally"]
  H -->|Accept| T["POST draft/accept · lock and verify receipt"]
  T -->|First acceptance| DB[("Experiment, revision 1, scenarios, events and binding")]
  T -->|Authorized replay| Q["Read current linked Experiment"]
  DB --> F["Live Studio · GET and versioned PUT"]
  Q --> F
```

* [Assistant](../frontend/src/features/assistant/AssistantPage.tsx) and
  [Registry review](../frontend/src/features/experiments/components/AgentReview.tsx)
  share a hook, planner selection, review panel and [HTTP service](../frontend/src/features/experiments/services/agentDraft.ts).
  The request contains one objective. The transcript and pending review are local to
  the page. There is no persistent multi-turn conversation or Engineering Memory retrieval.
* The [graph](../backend/app/modules/agents/engineering_agent/graph.py) defaults to
  wet-braking or generic templates. For Gemini the server binds a request-specific
  configuration outside graph state. The [planner](../backend/app/modules/agents/engineering_agent/llm_planner.py)
  uses structured function calling and strict Pydantic output. The objective is bound
  to the submitted text. Invalid plans fail before registration. No fallback or automatic retry.
* The [mapping registry](development/engineering-agent-parameter-mapping.md) defines
  12 identifiers and 38 source aliases. Speed, initial, target, lead and approach
  speeds use km/h. Friction is dimensionless. Following and target following distances,
  visibility, obstacle distance and LiDAR point-cloud noise standard deviation use
  metres. Lateral wind speed is an unsigned magnitude in m/s. Exact discrete values,
  order, repeats and run budget survive mapping. No grid expansion or conversion.
  Unsupported, ambiguous, duplicate and non-finite inputs fail validation.
* [Persistence](../backend/app/modules/experiments/service.py) registers a typed canonical
  snapshot after generation. The database guard protects evidence and permits one
  binding. First acceptance locks the receipt, checks the actor, SHA-256 digest,
  provenance, reviewed content and 30-minute lifetime. It commits the draft, revision,
  scenario references, SPECIFICATION_RECORDED, AI_DRAFT_ACCEPTED and link atomically.
  Acceptance never invokes the graph. A retry with the original body returns the
  current linked resource even after edits or expiry. Pending pre-snapshot receipts
  require new review. Linked legacy receipts retain verified replay.
* [Explorer](../engineering-explorer/README.md) runs independently on ports 5174 and
  8011. It provides research traces, parameter visualization, historical comparisons
  and proposal-only JSON. Its export is separate from the [Experiment v1 contract](../contracts/api/v1/experiment.schema.json).
  No Explorer persistence or acceptance path is required.

## Integration history

| Checkpoint | Change |
| --- | --- |
| `00fe1d7`, `228e8e5` | Gemini research planner, deterministic comparison, evaluation, visualizations and usage notes |
| `b23bb55` | Standalone research Explorer |
| `e43d15e`, `cd9a56e`, `39b5e9c` | Experiment foundation, persistent API, Registry and Studio |
| `cb4a940`, `c65c963` | Leena's partial F9 Task 06 and semantic graph merge preserving the research workflow |
| `7641b01` | Immutable snapshot and exact acceptance |
| `abaa030` | Canonical automotive mapping registry |
| `89cf90f`, `daf96c0` | Server-controlled Gemini and production F9 review UI |
| `39d9b99` | Gemini tool vocabulary and canonical name reconciliation |
| `085cc3e` | Original assistant became the primary live entry point |

## HTTP and browser reference

Prefix paths below with `/api/v1`. See [examples and error envelopes](api/engineering-agent.md),
[versioned editing](api/experiment-v1.md) and local [OpenAPI](http://127.0.0.1:8000/docs).

| Request | Expected behavior |
| --- | --- |
| GET `/health`, `/health/ready` | Process check, then database connectivity. Verify migration head separately. |
| GET `/engineering-agent/capabilities` | 200 with configured model and available, disabled or credentials_missing. No network probe to Google. |
| POST `/engineering-agent/draft` | Objective and optional deterministic or gemini planner. 200 with proposalId, draft, validation, planner and model. Writes a receipt only. |
| POST `/engineering-agent/draft/accept` | Original proposalId, accepted=true and exact draft. 201 first save, 200 replay, Location for both. |
| GET `/experiments?limit=25&offset=0`, GET `/experiments/{id}` | List or fetch current specifications. |
| POST `/experiments` | 201 manual draft. Never use this to bypass proposal review. |
| PUT `/experiments/{id}` | Submit specification and expectedSpecificationVersion. 200 creates a revision. On 409 compare with current content first. |

Open [Assistant](http://localhost:5173/assistant) or [Registry](http://localhost:5173/experiments?mode=live).
The Registry shortcut is `/experiments?mode=live&draft=agent`. Inspect the returned
conditions, parameters, units, metrics, budget and provenance. Rejecting clears the
local review without revoking a receipt. Explicit acceptance opens
`/experiments?mode=live&draft=<uuid>`. A refresh retrieves the latest saved revision.
Legacy tools and the demo drawer remain isolated.

## Local setup and startup

Use Python 3.12, Node 24, npm and PostgreSQL 17. Start in the repository root in
PowerShell. Use a trusted loopback-only workstation. Do not share the development
server or expose its ports to the Internet.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
Set-Location backend
if (!(Test-Path .venv)) { py -3.12 -m venv .venv }
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -e '.[test]'
```

Configure the ignored root `.env` privately. Set POSTGRES_USER, POSTGRES_PASSWORD,
POSTGRES_DB=twinlab, DATABASE_HOST=127.0.0.1 and DATABASE_PORT=15432 for the
verified Windows to WSL2 PostgreSQL 17.12 setup. For Docker use
`docker compose up -d db` from the root and host port 55432. Inside Compose use
db:5432. See [database setup](architecture/postgres-local-development.md). An
explicit DATABASE_URL overrides the component fields. Check root and backend
settings if the wrong server is selected.

For an authorized initial development setup verify the database first. These
commands target development only. Skip migration if the verified head is current.

```powershell
Remove-Item Env:TWINLAB_POSTGRES_TESTS -ErrorAction SilentlyContinue
& $py -B -c "from app.core.database import get_engine; c=get_engine().connect(); name=c.exec_driver_sql('select current_database()').scalar_one(); c.close(); raise SystemExit(0 if name=='twinlab' else 1)"
if ($LASTEXITCODE) { throw 'Unexpected development database' }
& $py -m alembic current
if ($LASTEXITCODE) { throw 'Cannot inspect development revision' }
& $py -m alembic upgrade f900063
if ($LASTEXITCODE) { throw 'Migration failed' }
& $py -m alembic check
```

Provision or reuse the [local engineer](architecture/f9-task-03-persistence.md#local-development-identity)
in that development database. Set APP_ENV=development and DEVELOPMENT_ENGINEER_ID
to its UUID privately. The same configured identity is shared by callers. Owner checks
on receipts cannot distinguish individuals who share it.

Leave F9_GEMINI_ENABLED=false for offline use. To enable approved external processing,
supply GOOGLE_API_KEY only to the backend through private process configuration
or ignored `backend/.env`, set F9_GEMINI_ENABLED=true and restart. Default
F9_GEMINI_MODEL is gemini-3.1-flash-lite. The alternative is gemini-3.5-flash-lite.
Never put secrets in VITE variables, browser code, shell history, screenshots or
shared logs. Compose does not forward the Gemini settings automatically. The native
backend procedure below avoids changing Compose. See [server configuration](development/f9-engineering-agent-gemini.md).

```powershell
# Backend terminal, from backend/
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
# Second terminal, from repository root
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/ready
Invoke-RestMethod http://127.0.0.1:8000/api/v1/engineering-agent/capabilities
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1
```

Use http://localhost:5173 to match the default allowed browser origin. Do not
submit a Gemini objective simply to test readiness. Generation transmits the
current objective to Google and may incur costs.

## Verification

Use a separate PowerShell terminal from the repository root. Automated provider
tests use mocks. Ensure external tracing is disabled and no real keys are required.
For database tests first follow the [dedicated procedure](architecture/postgres-local-development.md#test-migrations-and-execution).
Only `twinlab_test` is permitted. Some tests commit records there.

```powershell
Set-Location backend
$py = '.\.venv\Scripts\python.exe'
$env:F9_GEMINI_ENABLED = 'false'
Remove-Item Env:TWINLAB_POSTGRES_TESTS -ErrorAction SilentlyContinue
& $py -m ruff check .
& $py -B -m pytest -p no:cacheprovider -o addopts= -q
# Optional PostgreSQL verification after dedicated setup, WSL2 example
$env:DATABASE_PORT = '15432'
$env:TWINLAB_POSTGRES_TESTS = '1'
try {
    & $py -B -c "from app.core.database import get_engine,verify_test_database; c=get_engine().connect(); verify_test_database(c); c.close()"
    if ($LASTEXITCODE) { throw 'Stop before any database writes' }
    & $py -m alembic current
    if ($LASTEXITCODE) { throw 'Cannot inspect test revision' }
    & $py -m alembic check
    if ($LASTEXITCODE) { throw 'Check test migrations' }
    & $py -B -m pytest -p no:cacheprovider -o addopts= -q -ra
} finally {
    Remove-Item Env:TWINLAB_POSTGRES_TESTS -ErrorAction SilentlyContinue
}
```

```powershell
# Separate terminal, from repository root
Set-Location frontend
npm.cmd test
node tests/run-tests.mjs
npm.cmd run lint
npm.cmd run test:assistant
npm.cmd audit
npm.cmd audit --omit=dev
Set-Location ..\engineering-explorer
$env:PYTHONPATH = (Resolve-Path ..\backend).Path
..\backend\.venv\Scripts\python.exe -B -m pytest server -p no:cacheprovider -q
```

The [verification guide](testing/f9-task-06-engineering-agent-testing.md) includes
negative acceptance cases, concurrency, rollback, SQL inspection and engineering review.
The Edge test builds first, then intercepts HTTP requests at desktop and mobile sizes.
The test-only legacy bundle exercises HTTP branches against mocked fetch. It does
not enable unfinished services in the application.

## Historical research evidence

Source [final_comparison.csv](../backend/benchmarks/final_visualizations/final_comparison.csv)
with [per-trial evidence](../backend/benchmarks/results/) and
[selection code](../backend/benchmarks/visualize_final_results.py). These measurements
predate the integrated F9 workflow. No benchmark rerun was needed.

| Dataset | Planner | Attempts | Successful | Failed | Full match / all | Full match / successful | Mean successful seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Timed | Deterministic | 8 | 8 (100%) | 0 | 0/8 | 0/8 | 0.0019 |
| Timed | Gemini 3.1 Flash Lite | 16 | 13 (81.25%) | 3 | 13/16 | 13/13 | 3.2175 |
| Timed | Gemini 3.5 Flash Lite | 16 | 12 (75%) | 4 | 12/16 | 12/12 | 4.2729 |
| Timed | Gemini 3.5 Flash | 8 | 0 (0%) | 8 | 0/8 | N/A | N/A |
| Held out | Deterministic | 3 | 3 (100%) | 0 | 0/3 | 0/3 | 0.0036 |
| Held out | Gemini 3.1 Flash Lite | 3 | 3 (100%) | 0 | 3/3 | 3/3 | 6.5518 |
| Held out | Gemini 3.5 Flash Lite | 3 | 2 (66.7%) | 1 | 2/3 | 2/2 | 3.0107 |

The timed comparison uses eight objectives per trial and 48 selected attempts.
Use only `*_timed_trial_*_evaluation_v2_1.json` for 3.1 Flash Lite 01/02,
3.5 Flash Lite 02/03 and 3.5 Flash 01. The first selected trial supplies one
baseline per objective. Exclude the 3.5 Flash Lite timed configuration-debug trial
01 (all model attempts failed validation), prior evaluator versions and duplicate
benchmark_results.json. Keep the untimed trial separate. The two Lite models'
`*_heldout_trial_01.json` files cover three other objectives, nine attempts including
one baseline per objective.

Success means a planning response was obtained. Structural validity and expected
constraint adherence are separate checks. Evaluator v2.1 scores the fractions of
expected parameter and condition checks met. Full match requires success, validity
and all expected constraints. Held-out files lack separate adherence breakdowns.
Timed failure labels were three other errors for 3.1 Lite, four API errors for
3.5 Lite and six timeouts, one API error and one other error for 3.5 Flash.
The sample sizes, repeated objectives and service availability limit inference.
The observed results motivated the default Gemini model. They establish neither
universal superiority nor vehicle safety.

## Verification evidence by source

| Evidence | Observation | Scope |
| --- | --- | --- |
| Team's PostgreSQL-enabled regression at this checkpoint | 210 backend tests passed, zero skipped, head f900063 and no reported drift | Dedicated twinlab_test |
| Handover regression | 169 backend passes, 41 database skips, 25 Explorer API passes, 22 frontend service and routing passes plus 11 legacy passes | Mock providers, no available dedicated credentials in this process |
| Handover Edge regression | 1440 and 390 pixel widths passed, including cancellation, rejection, exact retry and Studio reload | Intercepted API responses. No database or live Gemini calls |
| Team's development browser verification | Gemini wet-road braking accepted and retrieved after refresh. Dense-fog braking through /assistant used speedKmh [20,40,60], visibilityMeters [25,50,100] and nine proposed runs. Accepted, edited to revision 2, both visible in Registry. | Real Gemini generation and PostgreSQL development persistence reported by the team. No simulator evidence |

A draft's proposed run count is a budget. No CARLA run, ROS2 bridge, Simulation Hub
dispatch, telemetry acquisition, safety verification or Engineering Memory retrieval
is part of this workflow.

## Dependency security decision

Both npm audits in `frontend/` on 19 December 2026 reported two affected runtime
packages. The high finding is react-router 6.30.6. The moderate react-router-dom
6.30.6 entry inherits its dependency's findings. The same versions were locked at
`39b5e9c`, `cb4a940` and `b23bb55`. The affected dependencies predate this integration.
The audit counts packages, while four advisories describe the underlying issues.

| GitHub advisory | Severity and first fixed version | Relevance |
| --- | --- | --- |
| [CVE-2026-53669](https://github.com/advisories/GHSA-wrjc-x8rr-h8h6) | Moderate, 7.18.0 | Link and useNavigate redirect handling. F9 navigation uses local routes and validated UUIDs. Keep external data out of navigation targets. |
| [CVE-2026-53666](https://github.com/advisories/GHSA-337j-9hxr-rhxg) | Moderate, 7.18.0 | SSR hydration error deserialization. This client-rendered Vite application has no identified SSR hydration path. |
| [CVE-2026-139997](https://github.com/advisories/GHSA-7m2v-44vx-v55w) | Moderate, 7.18.3 | Redirect path normalization. No application redirect() calls found. |
| [CVE-2026-139998](https://github.com/advisories/GHSA-x8j4-g9rr-8j87) | High, 7.18.3 | Route matching can consume excessive CPU. Browser path matching is relevant even without SSR. |

No patched 6.x release was listed. npm proposes react-router-dom 7.18.8, a major
upgrade requiring separate approval. No force fix, suppression or dependency change
was applied. Before public deployment, review the migration, rerun both audits and
regress route matching, lazy loading, navigation, deep links and both demo and live
workflows. Reachability observations do not clear audit findings.

## Troubleshooting and next work

| Symptom | Action |
| --- | --- |
| 503 or disabled planner | Check capabilities, backend key presence and flag privately. Verify the local actor, database, migration and API origin. Restart after settings changes. |
| 422 after a provider success | Check the error code. Separate scenario fields from sample lists. Use registered names with explicit units. Development logs expose only selected labels and redact arbitrary names. LangChain schema conversion warnings alone do not prove failure. |
| Timeout, cancellation or 502 | SDK timeout 30 s, browser generation 45 s, ordinary requests 15 s. Browser abort suppresses stale updates but server work may finish. No automatic retry. Review external availability before another billable attempt. |
| Uncertain save | Retry the identical receipt and reviewed draft. Check the Registry before creating a new proposal. A 409 on acceptance needs fresh review. |
| 409 on Studio save | Refresh, compare the latest revision, reconcile and submit with its expected version. |
| Tests skip PostgreSQL | Verify the dedicated flag, actual connected name and head. An explicit URL takes precedence. Never point tests to twinlab. |

Before wider use, address the router upgrade, replace the shared identity with real
authentication and authorization, define proposal retention and sensitive-data
handling, and add domain-specific parameter validation. Future execution needs a
separate authorized simulation gate. Treat the historical benchmark files as
read-only. No production readiness or safety certification follows from these checks.
