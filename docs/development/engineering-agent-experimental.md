# Engineering Agent — Experimental Technical Reference

**Status:** Historical Phase 1 reference. See [Task 06](../api/engineering-agent.md) for the live review and persistence integration.
**Last source review:** 2026-12-07  
**Audience:** engineers continuing the experimental Engineering Agent work

This document distinguishes working F9 code from mock behavior and planned functionality.
The isolated source prototype remains at `C:\Users\EG\Desktop\twinlab-agent-test`; its core
has been adapted into the F9 backend. F9 now contains the agent graph, schemas, offline
tools, and focused tests. Task 06 adds a separate live Draft workflow. Statements below about
missing integration describe the earlier baseline. Execution approval and simulation remain outside this task.

## 1. Purpose and intended role

TwinLab AI is intended to support an engineering experimentation loop: express a test
objective, formulate a structured experiment, validate it, review it, execute approved work
through a simulator boundary, and learn from its results.

The Engineering Agent is intended to assist with the **formulation** part of that workflow.
It should translate an engineer's objective into a reviewable experiment proposal, make the
proposal's assumptions and validation visible, and eventually use approved Engineering
Memory to inform future proposals. It is not intended to own experiment persistence,
approval authorization, simulator control, or the Simulation Hub.

The integrated F9 core remains an offline deterministic implementation of the formulation
workflow. Its planner uses a small keyword rule and fixed draft templates. It is not an
LLM-powered agent.

## 2. Current implementation

The integrated core is under `backend/app/modules/agents/engineering_agent/` in F9. The
parent `agents` package is reserved for specialized sibling agents; the original source
prototype remains under `C:\Users\EG\Desktop\twinlab-agent-test\backend`.

| Component | Current state | Implementation |
| --- | --- | --- |
| Graph and workflow | Implemented in F9 and exercised by F9 tests | [`backend/app/modules/agents/engineering_agent/graph.py`](../../backend/app/modules/agents/engineering_agent/graph.py) |
| Draft/result schemas | Implemented in F9 and exercised by F9 tests | [`backend/app/modules/agents/engineering_agent/schemas.py`](../../backend/app/modules/agents/engineering_agent/schemas.py) |
| Validation and mock tools | Implemented; scenario identifier is explicitly mock-only; execution tool is disabled | [`backend/app/modules/agents/engineering_agent/tools.py`](../../backend/app/modules/agents/engineering_agent/tools.py) |
| Prototype HTTP API | Exists only in the isolated prototype; not mounted in F9 and not copied into F9 | `C:\Users\EG\Desktop\twinlab-agent-test\backend\app\api\v1\engineering_agent.py` |
| F9 tests | Implemented for graph workflow, schema validation, mock scenario behavior, and execution restrictions | [`backend/tests/test_assistant_agent.py`](../../backend/tests/test_assistant_agent.py), [`backend/tests/test_assistant_agent_schemas.py`](../../backend/tests/test_assistant_agent_schemas.py) |
| Prototype documentation | Setup and scope notes for the isolated workspace | `C:\Users\EG\Desktop\twinlab-agent-test\README_STEP1.md` |
| F9 agent module | Parent package and `engineering_agent/` subpackage implemented; `.gitkeep` retained | `backend/app/modules/agents/` |
| F9 memory module | Not implemented; directory contains only `.gitkeep` | `backend/app/modules/memory/` |
| F9 Assistant endpoints | Not implemented; the existing v1 router still only registers health endpoints | `backend/app/api/v1/` |

### Graph and state

`EngineeringAgentState` in
[`backend/app/modules/agents/engineering_agent/graph.py`](../../backend/app/modules/agents/engineering_agent/graph.py) is a
`TypedDict` with:

- `objective: str`
- optional `draft: dict[str, Any]`
- optional `validation: dict[str, Any]`
- optional `scenario: dict[str, Any] | None`

`build_engineering_agent()` constructs and compiles a LangGraph `StateGraph`. Each invocation
uses the following fixed linear sequence:

1. `understand_request` checks that the objective is a string, trims it, and rejects missing
   or blank text.
2. `plan_experiment` selects a deterministic draft based on keywords.
3. `validate_plan` parses the draft as `ExperimentDraft` and calls
   `validate_experiment`.
4. `prepare_mock_scenario` skips scenario creation for an invalid validation result;
   otherwise it calls `create_scenario`.
5. The graph reaches `END`.

There are no conditional graph edges, LLM node, checkpoint store, retries, or persistent
conversation state.

### Planning and schemas

`plan_experiment` in F9 treats an objective as wet braking when it contains a braking substring
(`"brak"`) and either `"wet"` or `"rain"` (case-insensitive). That path produces a rain/wet
road draft with speed values `[30, 50, 70]` km/h, friction values `[0.3, 0.5, 0.7]`, three
evaluation metrics, and a run budget of 9. Other objectives receive the generic clear/dry
road draft, speed values `[30, 50, 70]`, two metrics, and a run budget of 3. These are fixed
templates, not values extracted from the request.

`schemas.py` defines:

- `ScenarioDraft`: non-empty `name`, `environment`, `weather`, `road_surface`, and
  `traffic_level`; unknown fields are forbidden.
- `ExperimentDraft`: non-empty objective, nested `ScenarioDraft`, non-empty parameter names
  and finite numeric values, at least one non-empty evaluation metric, and a run count from
  1 through 10,000. It rejects an empty parameter mapping and empty parameter value lists.
  The run count is explicitly independent of the Cartesian product of parameter values.
- `ValidationResult`: `valid` must be true exactly when `errors` is empty.
- `MockScenarioResult`: an explicitly named `mock_scenario_id`, status string, and message.

`validate_experiment` checks for an objective, metrics, and a run count of at least one. Most
of these conditions are also constrained by `ExperimentDraft` schema validation before the
tool is called; this validation function is deterministic and does not contact a simulator.

### Tools and API behavior

- `create_scenario` generates a random UUID in `mock_scenario_id`, returns status `"draft"`,
  and says it was prepared in memory only. It does not write a database record or create a
  TwinLab F9 Scenario.
- `run_simulation(approved=False)` raises `PermissionError`.
  `run_simulation(approved=True)` raises `NotImplementedError` because execution is not
  implemented and no simulator is connected. The graph does not call this function.
- `create_experiment_draft(objective)` invokes the F9 graph and returns its state.

The isolated prototype router defines `POST /api/v1/engineering/drafts`. It accepts a
`DraftRequest(objective)` with extra fields forbidden and returns `DraftResponse` containing
`draft`, `validation`, and an optional mock `scenario`. Request validation errors return
422. Workflow exceptions are logged and surfaced as a sanitized 500 response. The router
does not define a simulation execution route. This route was deliberately not copied into
F9; its tests mounted it in a temporary standalone FastAPI app.

### Test coverage

The F9 tests exercise:

- Wet-braking and generic deterministic drafts.
- Missing, blank, and non-string objectives, including missing graph state.
- Schema rejection of unknown/missing fields, blank strings, empty or non-finite ranges,
  empty metrics, and invalid run counts.
- Run budget independence from the parameter-grid size.
- Validation-result consistency.
- Mock scenario shape, failure propagation, and suppression after invalid validation.
- Independent state across repeated graph calls.
- The disabled execution behavior with and without the `approved` argument.

The tests do not cover the prototype API, F9 startup/router mounting for an Assistant
endpoint, an `AgentMessage` adapter, persistence, real memory retrieval, an LLM, simulator
connectivity, or execution.

## 3. Relationship to TwinLab F9

### Backend registration points

F9 uses a modular-monolith layout. [`backend/app/main.py`](../../backend/app/main.py) imports
`api_router` and mounts it with `settings.api_v1_prefix`, whose default is `/api/v1` in
[`backend/app/core/config.py`](../../backend/app/core/config.py).
[`backend/app/api/v1/router.py`](../../backend/app/api/v1/router.py) currently includes only
the health router. The agent core is integrated as a backend module, but no Assistant
endpoint is registered. The next API integration point is:

- Engineering Agent logic and schemas under
  `backend/app/modules/agents/engineering_agent/` (implemented); future specialized agents
  can be added as sibling packages.
- An HTTP adapter under `backend/app/api/v1/endpoints/assistant.py`.
- Registration of that router in `backend/app/api/v1/router.py`.

The F9 `agents` parent package contains the `engineering_agent` subpackage with the
integrated graph, schemas, tools, and initializer. The `memory` module still contains only
`.gitkeep`. F9 imports its own adapted agent module, not the isolated prototype. LangGraph
and Pydantic are declared directly in F9's `backend/pyproject.toml`.

F9 also has global request-validation and HTTP exception handlers in `main.py`: these return
responses with `detail` and a `status` field. Any future Assistant endpoint must be tested
under those application handlers, not only under the prototype's standalone FastAPI test app.

### Existing frontend contract and flow

The Assistant frontend uses `AgentMessage` from
[`frontend/src/lib/types.ts`](../../frontend/src/lib/types.ts). An agent message includes
`id`, `role`, `timestamp`, and `content`, with optional reasoning stage, tool calls, a
frontend-shaped proposed experiment, and memory citations.

[`frontend/src/features/assistant/services/assistantService.ts`](../../frontend/src/features/assistant/services/assistantService.ts)
expects:

- `GET /assistant/messages` to return `AgentMessage[]`.
- `POST /assistant/draft` with `{ prompt, experimentId?, runId? }` to return one
  `AgentMessage`.

The API base defaults to `http://localhost:8000/api/v1`; the mock-data mode is enabled
unless `VITE_USE_MOCK_DATA` is set to the string `"false"`. The Assistant page and message
types therefore exist, but the live backend paths do not. In mock mode the service returns
frontend mock messages instead of calling F9.

The prototype API is not wire-compatible with that service, and it has not been installed
as an F9 endpoint:

| Concern | Isolated prototype | F9 frontend expectation |
| --- | --- | --- |
| Route | `POST /api/v1/engineering/drafts` | `POST /assistant/draft` relative to the `/api/v1` base |
| Request | `{"objective": "..."}` | `{"prompt": "...", "experimentId": "...", "runId": "..."}` |
| Response | `draft`, `validation`, `scenario` | One `AgentMessage` |
| History | No history route | `GET /assistant/messages` returns `AgentMessage[]` |
| Draft shape | Nested scenario and parameter-range mapping | Flat `proposedExperimentDraft` fields, including `scenarioId`, speed/friction bounds, and `targetRuns` |
| Scenario identity | New in-memory UUID for each mock result | F9 Scenario resource uses a UUID and a separate provisional resource contract |

The prototype's UUID must not be presented as a persistent F9 scenario ID. The current
frontend's `submitDraftToStudio` hands a proposal to `createDraftExperiment`; when the
provided scenario ID is not found locally, `buildDraftExperiment` falls back to the first
scenario. A backend adapter must not pass the prototype mock UUID through as though it
identified an F9 Scenario.

The Assistant page currently labels the workflow as human-gated and describes an Engineer
Approval Gate. That label is not evidence of server-side enforcement. The visible Studio
handoff creates a draft; F9's current API router does not register experiment creation or
approval routes, and the isolated prototype has no approval API.

### F9 contracts

The JSON Schemas under [`contracts/api/v1/`](../../contracts/api/v1/) are explicitly
provisional for Experiment, Scenario, Run, and Telemetry; they are not current F9 resource
endpoints or finalized domain requirements. The prototype's `ExperimentDraft` and
`ScenarioDraft` are separate Pydantic models, not implementations of those contracts.
In particular, the prototype scenario has descriptive fields and no F9 UUID/timestamps,
while the provisional F9 Scenario contract requires an `id`, `name`, `configuration`,
`createdAt`, and `updatedAt`.

The Simulation Hub submission and event schemas under
[`contracts/simulation/v1/`](../../contracts/simulation/v1/) are also provisional message
envelopes. They do not imply a deployed Hub, endpoint, transport, or simulator adapter. No
F9 contract for `AgentMessage` is present in the inspected API contracts.

### Required next API adapter

The adapter is not implemented. It must:

1. Register `POST /assistant/draft` and `GET /assistant/messages` under the existing
   `/api/v1` prefix in `backend/app/api/v1/router.py`; endpoint router paths must not repeat
   `/api/v1`.
2. Validate a request containing `prompt` and optional `experimentId`/`runId`, then pass
   `prompt` to `create_experiment_draft` as the objective.
3. Treat `experimentId` and `runId` as optional contextual identifiers only in this
   milestone. Do not query or mutate those resources until F9 resource services and
   contracts exist, and reject or safely define semantics for unknown identifiers.
4. Map objective and validated draft fields to the frontend `AgentMessage` contract:
   allocate a message ID and timestamp, set `role="agent"` and human-readable content, and
   populate `proposedExperimentDraft` with title/objective, speed and friction bounds,
   weather, traffic, run count, and a valid F9 `scenarioId`. The graph's
   `MockScenarioResult.mock_scenario_id` is not a valid persisted scenario reference and
   must not be used for `scenarioId`.
5. Translate validation errors into an explicit response/message without claiming
   persistence or execution. Return an empty message list from `GET /assistant/messages`
   until a real history policy/store is implemented; do not imply conversations persist.
6. Preserve F9's global `detail`/`status` error response conventions and test the mounted
   paths and response shape.

The frontend's `submitDraftToStudio` currently falls back to the first local scenario when
its proposed `scenarioId` is unknown. The adapter must therefore either resolve an existing
F9 scenario through a future explicit service or withhold the Studio handoff; passing the
mock UUID would risk attaching the draft to an unrelated scenario.

Conversation persistence and `GET /assistant/messages` semantics need a deliberate decision.
Until persistence is implemented, a documented empty history response is preferable to a
response that implies messages are stored.

## 4. Architecture and workflow

### Implemented F9 core workflow

```mermaid
flowchart LR
    A[Objective string] --> B[understand_request<br/>trim and reject blank]
    B --> C[plan_experiment<br/>keyword-based fixed templates]
    C --> D[validate_plan<br/>Pydantic schema and deterministic checks]
    D --> E{validation.valid?}
    E -- no --> F[scenario = null]
    E -- yes --> G[prepare_mock_scenario<br/>random UUID in memory]
    F --> H[END]
    G --> H
```

The F9 graph is a core module only. The isolated prototype still has a separate draft-only
FastAPI router, but that router is not connected to F9.

### Intended future architecture — not implemented

```mermaid
flowchart LR
    U[Engineer] --> UI[Assistant frontend]
    UI --> API[F9 Assistant API adapter]
    API --> AG[Engineering Agent]
    MEM[(Engineering Memory<br/>authorized retrieval)]
    MEM --> AG
    AG --> D[Validated editable experiment proposal]
    D --> H[Human approval<br/>server-side authorization and audit]
    H -->|approved| RUN[Run management]
    RUN --> HUB[Simulation Hub]
    HUB --> AD[Simulator adapter]
    AD --> SIM[Simulator<br/>for example CARLA]
    SIM --> TEL[Telemetry and run results]
    TEL --> ANA[Results analysis and comparison]
    ANA --> MEM
    ANA --> UI
```

The target diagram represents staged work. Approval authorization, persistence, Hub
dispatch, simulator adapters, telemetry ingestion, analysis, and Memory retrieval are not
provided by the isolated prototype or current F9 backend.

## 5. Safety, data, and limitations

| Area | Verified current state |
| --- | --- |
| Planning intelligence | F9 core uses deterministic keyword rules and fixed values; no LLM/provider calls |
| Persistent memory | None; each graph invocation uses in-memory state and has no checkpointer |
| PostgreSQL / SQLAlchemy | Agent core does not connect to either. F9 declares database dependencies for its broader backend, but its memory module is empty. |
| pgvector / Redis | No Engineering Agent memory or state uses these systems. |
| CARLA / ROS 2 | No connection, SDK use, or execution path in the integrated core. |
| Simulation Hub | Not implemented; F9 documents only provisional simulator-independent contracts. |
| Simulation execution | Unavailable. `run_simulation` always raises; there is no F9 execution endpoint and the graph does not call it. |
| Human approval | Not enforced server-side. The `approved: bool` parameter is a placeholder, not an authorization mechanism. |
| Scenario preparation | Mock only: `mock_scenario_id` is an in-memory UUID, not a persistent F9 Scenario. |
| Frontend conversation state | The existing frontend can hold messages in client state and use mock response data. The F9 backend has no conversation-history endpoint or persistence. |
| Live frontend integration | Not available: the F9 router has no Assistant endpoints, and the prototype endpoint contract differs from the frontend contract. |

Do not treat UI labels, mock tool-call statuses, an `approved` boolean, a UUID, or a
provisional contract as proof of authorization, persistence, or execution. Before enabling
any execution path, approval must be checked against server-side persisted state with
authorization and audit behavior; the execution service must be deliberately implemented
behind the Simulation Hub boundary.

## 6. Setup and testing

### F9 backend commands

These commands follow [`backend/README.md`](../../backend/README.md) and
[`backend/pyproject.toml`](../../backend/pyproject.toml). From the repository root in
PowerShell:

```powershell
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

F9 requires Python `>=3.12,<3.13`. `backend/pyproject.toml` now declares
`langgraph>=1.0,<2` for the graph and `pydantic>=2.7,<3` because the agent schemas import
Pydantic directly. The existing pytest constraint remains `pytest>=8.3,<9`; it was not
changed for this integration. The backend readiness endpoint reports database availability;
configure the existing `DATABASE_URL` setting only when a configured database is needed.

### Isolated prototype commands

The prototype has no `pyproject.toml`, requirements file, or lock file. Its README lists
these direct dependencies and test invocation. Run them in a separate Python environment,
not the F9 backend environment:

```powershell
python -m pip install "langgraph>=1.0,<2" "fastapi>=0.115,<1" httpx pytest
$env:PYTHONPATH = "backend"
python -m pytest backend\tests -q
```

The F9 backend's pytest command does not discover tests in the external prototype directory.
The integrated core is covered by the new F9 tests listed below; the external prototype
suite remains separate.

### F9 verification result for this integration

Using the existing F9 Python 3.12.10 virtual environment after the approved LangGraph
installation:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_assistant_agent.py tests\test_assistant_agent_schemas.py -q
```

Result: **31 passed, 0 failed, 0 skipped** (31 test cases; exit code 0).

The complete backend suite was run from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Result: **37 passed, 0 failed, 0 skipped** in 2.03 seconds (exit code 0).

Additional checks, also from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m compileall -q app tests
.\.venv\Scripts\python.exe -m pip check
```

Ruff reported `All checks passed!`; compilation completed with exit code 0; `pip check`
reported `No broken requirements found.` The earlier isolated prototype run reported
**39 passed, 0 failed, 0 skipped** under Python 3.12 with LangGraph 1.2.25, Pydantic 2.14.4,
FastAPI 0.165.2, HTTPX 0.29.0, and pytest 9.2.0. That is a historical result for the
isolated test suite, not a test of the integrated F9 module.

### Checks required after integration

At minimum, integration work should pass the F9 backend pytest and Ruff commands above, plus
focused tests for:

- Graph planning, schema validation, and no cross-invocation state reuse.
- F9 route mounting and final `/api/v1/assistant/...` path composition.
- Frontend request parsing and `AgentMessage` response adaptation.
- F9's global validation/HTTP error response shape.
- Explicit no-history or persistence behavior for `GET /assistant/messages`.
- No execution route/tool invocation, no simulator connection, and no persistent scenario
  claim from the mock tool.
- Frontend type-check/build after any Assistant service/UI changes (`npm run lint` and
  `npm run build` from `frontend/`).

## 7. Staged implementation roadmap

Stages below distinguish existing code from proposed work. A stage is not complete because
its architecture appears in this document.

| Stage | Status | Prerequisites and likely files | Acceptance criteria |
| --- | --- | --- | --- |
| 1. Engineering Agent core | **Complete in F9 as an offline planning core** | `backend/app/modules/agents/engineering_agent/`; LangGraph and direct Pydantic dependencies declared in `backend/pyproject.toml` | Complete for the current milestone: graph, schema, deterministic planning, validation, mock preparation and execution guard are covered by tests. No HTTP, persistence, or simulator side effects. |
| 2. F9 Assistant API integration | **Not implemented; immediate next backend stage** | Align draft with provisional F9 contracts; `backend/app/api/v1/endpoints/assistant.py`, `backend/app/api/v1/router.py`, and `backend/tests/` | Route mounted under `/api/v1`; accepts frontend request shape and returns tested `AgentMessage`; F9 error handlers honored; history behavior explicitly non-persistent or documented otherwise; no execution route. |
| 3. Frontend Assistant integration | **UI and mock service exist; live API integration not verified/implemented** | Stage 2; `frontend/src/features/assistant/services/assistantService.ts`, `frontend/src/features/assistant/AssistantPage.tsx`, `frontend/src/lib/types.ts`, and `frontend/src/hooks/useTwinLab.tsx` | With mock mode disabled, Assistant submit/history use working endpoints; type-check/build pass; scenario IDs map to actual F9 scenarios before Studio handoff; UI clearly identifies non-persistent/demo behavior. |
| 4. Human approval enforcement | **Not implemented server-side** | Define user identity, authorization policy, persisted approval state, and audit record; then add approval service/endpoint and tests | An authenticated actor can approve only an eligible persisted draft; server verifies authorization/state and records the decision; no caller-supplied boolean can authorize execution. |
| 5. Engineering Memory and persistence | **Not implemented** | Decide database schema, retention, access controls, conversation policy, and whether/when vector retrieval is needed; F9 `modules/memory/` is empty | Persisted entries are scoped and retrievable with provenance/access controls; Assistant history behavior is explicit; retrieval is tested and cannot invent citations. |
| 6. Simulation Hub integration | **Contracts only; Hub is not implemented** | Define transport, identity, idempotency, retries, cancellation, limits, and adapter lifecycle; see `contracts/simulation/v1/` and `docs/integrations/simulation-hub.md` | Approved run requests cross a simulator-neutral Hub boundary with correlation/idempotency and authorization; validated status/event handling is tested without importing simulator SDKs into core modules. |
| 7. CARLA execution and telemetry | **Not implemented** | Stage 6; CARLA adapter deployment/licensing/environment, scenario mapping, and telemetry contract alignment | Only authorized Hub jobs reach the adapter; bounded execution, cancellation/failure behavior, run correlation, and telemetry ingestion are tested in the supported deployment environment. |
| 8. Results analysis and experiment comparison | **Not implemented** | Persisted run/telemetry/evaluation data and approved KPI semantics | Analysis is reproducible and evidence-linked; comparisons use defined metrics and produce reviewable recommendations without modifying or executing experiments. |
| 9. ROS 2 and baseline Driving Agent | **Not implemented by the Engineering Agent prototype** | Hub/adapter boundaries plus versioned Driving Agent interface, ROS 2 environment, and safety/performance requirements | Baseline driving integration is isolated behind an adapter/interface and validated independently; simulator and ROS failures cannot bypass authorization or corrupt run records. |
| 10. Evaluation, Red-Team, Vision-Action, and VLA capabilities | **Not implemented here** | Stages 4–9, model/data governance, evaluation methodology, risk approvals, and compute/deployment decisions | Each capability has an explicit evaluation and safety case; Red-Team budgets and stop conditions are enforced; candidate results remain reviewable and do not self-promote to execution. |

## 8. Decision log and open risks

### Decisions reflected in the integrated core

- Keep graph workflow, Pydantic schemas, tools, and HTTP adapter in separate modules.
- Keep the initial planner offline and deterministic; do not imply that it is LLM-powered.
- Model `number_of_runs` as an explicit run budget independent of parameter grid size.
- Keep mock scenario creation in memory and make its mock status explicit.
- Keep simulation execution unavailable, including when `approved=True`.
- Keep simulator integrations outside the agent core; the F9 Simulation Hub document calls
  for simulator-neutral contracts and adapter boundaries.

### Deliberately deferred

- LLM planning, prompt management, and model/provider selection.
- F9 API registration and frontend request/response adapter.
- Conversation, experiment, scenario, approval, or memory persistence.
- Shared-domain-schema alignment and stable F9 scenario identifier mapping.
- Server-side approval authorization and audit.
- PostgreSQL/pgvector/Redis integration for agent memory or state.
- Simulation Hub service/transport, simulator adapters, CARLA/ROS 2 execution, telemetry
  ingestion, analysis, Red-Team, Vision-Action, and VLA capabilities.

### Questions and production risks

1. Which F9 domain schema is authoritative for an editable agent draft, and how should its
   parameter ranges map to provisional Experiment/Scenario contracts?
2. How will a proposed scenario map to an existing or newly persisted F9 Scenario without
   using a mock UUID or silently falling back to an unrelated scenario?
3. Should `GET /assistant/messages` return an empty list until persistence exists, or should
   the product wait to expose history until a conversation store is ready?
4. Which identity and authorization source will enforce approval, and what audit fields and
   state transitions are required before queueing?
5. Are the planner's thresholds, metrics, and fixed templates suitable for engineering use?
   Current validation is structural, not a domain-safety certification.
6. What run-budget semantics, resource limits, simulator capabilities, and stop/cancel
   guarantees apply before any real execution is enabled?
7. What retention, access, provenance, and data-quality rules govern Engineering Memory?
8. F9 now declares LangGraph and Pydantic directly. Its test extra still pins pytest below 9,
   while the historical isolated run used pytest 9.2.0; continue testing against F9's
   declared dependency ranges rather than assuming prototype-environment compatibility.
9. The frontend's Assistant copy currently suggests a human gate, and non-mock UI flows
   expect several backend APIs that are not registered in the current F9 router. Avoid
   presenting the live Assistant workflow as integrated until those paths and safeguards
   are implemented and tested.

This reference should be updated alongside each accepted implementation stage. Update the
status tables, route/contracts, diagrams, test command/results, and open risks from the
code that actually lands; keep future architecture explicitly labeled until implemented.
