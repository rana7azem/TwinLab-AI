# TwinLab F9 · Task 01 — Experiment management audit

18 December 2026 · Decision proposal for review · No routes or storage introduced

**Recommendation.** Make a Draft with a server-owned identity and a numbered specification the first persistent unit. Keep the UI view model and agent proposal separate from the wire format. A successful save says nothing about simulator compatibility or permission to execute.

## 1. Repository and evidence

Initial `git status --short --branch -uall` showed `experimental/engineering-agent` at `cc0ee94`, tracking the same branch on origin with no reported divergence. No staged, unstaged or untracked changes were listed. This describes local Git state without fetching. Ignored environments and all existing work were left in place. This report is the sole addition.

Developer-reported baseline, not rerun for this audit — Python 3.12.10, editable install with test extras, 37 pytest passes, Ruff clean, frontend npm ci, lint and build successful. The npm audit below was run separately.

Repository evidence includes [the developer guide](../TwinLab-Architecture-and-Developer-Guide.pdf) pp. 3, 7–8, 13, [API conventions](../api/frontend-backend.md), [the provisional resource](../../contracts/api/v1/experiment.schema.json) and [UI types](../../frontend/src/lib/types.ts). External design evidence is under sibling `../TwinLab_Submission/` relative to the repository root, outside this commit:

- `references/TwinLab_AI_SRS_Milestone5_Updated.docx`, FR-01–32 and Appendix B, including OD-12.
- `diagrams/source/` figures 02 and 02A (logical ERDs), 04A (creation and validation), 04B (human decisions), 07A (classes), plus `docs/erd/data-integrity.md`.

Assumption — this submission is the intended diagram set. Confirm revision before freezing v1. Its Java starter observations describe another checkout. The Python source here determines implementation status. Preserve SRS priority and clarification labels, especially for withdrawal and failure behavior.

## 2. Implementation inventory

### Backend

- `backend/pyproject.toml` targets Python 3.12, FastAPI, Pydantic 2/settings, SQLAlchemy 2.0, psycopg 3, Alembic and LangGraph 1. Compose supplies PostgreSQL 17 with a psycopg URL. No running database was assumed or probed.
- `app/main.py`, `api/v1/router.py` and `endpoints/health.py` expose GET health and health/ready under the configured prefix (default /api/v1). Readiness can return 503. CORS and HTTP/request validation handlers exist. No business router, identity enforcement, Experiment model, repository, service, API DTO or agent endpoint exists.
- `core/config.py` supplies DATABASE_URL. `core/database.py` lazily builds a synchronous engine with pre-ping and a session factory. The dependency closes sessions. A future operation must own its commit and rollback. Readiness runs SELECT 1, which cannot establish schema readiness.
- `alembic.ini` and `migrations/env.py` support online/offline operation using settings, but target_metadata is None. No mapped business metadata or migration revisions. Future autogeneration needs model registration and metadata wiring.
- Tests cover health, mocked connectivity, schema validity/unique identifiers, agent schemas and graph/tools. Schema meta-validation does not establish sample conformance, UUID enforcement, transition integrity or database behavior. Agent Pydantic models are internal (section 6).

### Frontend

| Area | Current path and integration gap |
| --- | --- |
| Transport | `services/api.ts` defaults to http://localhost:8000/api/v1 via VITE_API_BASE_URL. VITE_USE_MOCK_DATA must equal the string false to disable demo mode. Fetch, abort/timeout, token-provider hook and FastAPI error formatting are reusable. Generic casts supply no runtime validation. Preserve structured errors before formatting. |
| Workspace | `hooks/useTwinLab.tsx` seeds experiments, scenarios, runs, messages, memory, alerts, activity and red-team data from `services/mockData.ts`. Live startup uses Promise.all for seven resources, with separate red-team loading. One missing endpoint can break initialization. Isolate Experiment loading behind a feature-specific data source before switching it on. Never merge demo references into live writes. |
| Experiments | ExperimentsPage selects registry or Studio. Both use workspace state. `features/experiments/services/experimentsService.ts` has list/create/update/approve HTTP branches. Mocks echo saves as persisted. Live writes send full view objects and may treat empty responses as saved input. Require a decoded server response, reconcile server IDs, add detail and validation calls and replace client approval fields. |
| Validation | `lib/validation.ts` checks objective, ranges/budget, CARLA selection and VSI candidate configuration locally. The hook saves local validation via create/update. These are UI hints only. A configured adapter name cannot demonstrate constraint compliance. |
| Assistant | AssistantPage and drawer use workspace messaging and draft handoff. The assistant service seeds messages and generates mock replies or expects GET /assistant/messages and POST /assistant/draft. Neither exists. Its AgentMessage shape differs from graph state. |
| Other screens | Scenario and simulation services and workspaceService have mock/live branches for scenarios, runs, memory, alerts, activity and Red-Team review. Dashboard, analytics, failure analysis and safety views consume workspace/demo projections. No corresponding business API is live. |

## 3. Proposed canonical Experiment v1

### Conflicts and resolution

| Evidence | Proposed resolution |
| --- | --- |
| Closed draft-2020-12 resource requires id, name, objective, status and both times. UI requires title and code. ERD and agent center on objective. | Keep optional display name mapped from title. Show objective when absent. No mandatory code or invented naming rule. Retain optional description and extensions. |
| JSON accepts draft/active/archived. UI has nine uppercase states. Agent mock status describes a scenario. | Use Appendix B states below. Never guess which lifecycle stage active means. Require explicit reconciliation for legacy data. |
| UI uses arbitrary string IDs such as scen-eb-wet, an author label, local timestamps and a single scenarioId. Provisional Scenario makes experimentId optional, requires configuration and updatedAt. ERD assigns each Scenario to one Experiment and shows only created_at. | Use real UUID ownership, zero or more embedded scenario inputs and server timestamps. Distinguish library templates from owned scenarios. Reconcile the standalone Scenario schema separately before exposing it. |
| UI has targetRuns, completedRuns, nested ranges, VSI, methodology, tags, demo/persistence flags, AI analysis and aiGeneratedDraft. ERD has planned run_count, provenance, execution path and variation method. | Map targetRuns to runCount, derive progress from Runs later, preserve path-specific configuration in the specification. Replace the AI flag with provenance. Keep analysis, tags, UI flags, presentation labels and approval summaries outside core writes. |
| Neither provisional resource nor UI binds validation/approval to a version. UI checks, agent valid/errors and persisted violations differ. | Use server versions, hashes and structured results. Return decisions separately. Never translate a UI check or graph result into a persisted pass. |

This changes a closed provisional schema. Obtain explicit pre-release replacement approval before publishing under v1. If already relied on as stable, follow the documented coordinated schema-ID and endpoint major bump. No existing contract changes here.

### Wire rules

JSON camelCase, closed named objects, snake_case internally. Required unless marked optional or nullable. Reject unknown write fields. Only explicit extension/configuration maps admit additional keys within their approved schema. Omitted optional properties carry no value. Reject null except where specified.

| Resource field | Meaning and ownership |
| --- | --- |
| id, createdBy | Server-issued Experiment UUID and authenticated User UUID. All IDs use canonical lowercase hyphenated UUID strings (8-4-4-4-12). Validate syntax and ownership independently. No UUID generation version mandated. |
| sourceType, sourceExperimentId | Server derives manual, ai_drafted, red_team_candidate or follow_up from trusted workflow context. Source UUID nullable for originals, required for duplication or linked follow-up. A duplicate gets its own ID and version 1. |
| status, failureCategory | Server lifecycle enum and nullable experiment failure category. A failed safety evaluation alone does not imply FAILED. |
| createdAt, updatedAt | Server UTC RFC 3339 date-time strings ending in Z. Equal at creation. Preserve createdAt, update updatedAt on committed resource changes, never earlier than creation. |
| specificationVersion, schemaVersion | Positive integer starting at 1 per Experiment and immutable specification schema identifier respectively. Neither is the HTTP major version. |
| specification | Required write and read object described below. Store its canonical SHA-256 digest server-side. |

Proposed Draft minimum is a trimmed nonempty **objective** and a **scenarios** array, possibly empty per 02A. Optional name (nonblank), description (string) and extensions (object) live inside specification. Treat changes to any accepted specification content as revisions. This conservative policy includes display edits and needs approval.

For a complete FR-06/12–16 specification require scenarioFamily, at least one scenario, simulationConfig, drivingAgentConfig (including drivingAgent), executionPathConfig (including executionPath) and executionPlan (variationMethod and positive integer runCount). These may be absent while drafting. Proposed method tokens are random and grid. Each supplied scenario has name and parameterDefinition. Emergency braking needs speedKmh and friction ranges with finite numeric min ≤ max for validation. Keep units explicit. Weather and traffic depend on adapter support. Do not infer step, sampling, simulator bounds, metric requirements or a budget cap from mock data. Bind the configuration object shapes to reviewed versioned schemas before enabling validation. The UI's VSI settings belong to the applicable execution path. Scenario inputs are values, with persistent child IDs assigned separately by the server.

**Lifecycle.** DRAFT → VALIDATED → QUEUED → RUNNING → EVALUATING → ANALYZING → COMPLETED → ARCHIVED. Only both deterministic checks can promote a Draft. Only explicit human approval can queue. Rejection or edit of VALIDATED returns to DRAFT and supersedes validation. A pre-dispatch approved edit invalidates approval and returns to DRAFT atomically. Confirm independent withdrawal from QUEUED and failure clarifications under OD-12. Appendix B includes RUNNING → FAILED and proposes EVALUATING → FAILED. Retain completed runs and failure category. Reuse and follow-ups create linked Drafts while preserving the source, including from ANALYZING or FAILED where applicable. No APPROVED, REJECTED or REUSED state. Deny other transitions. First persistence slice emits DRAFT only.

## 4. Illustrative HTTP exchanges

All paths below are future authenticated operations. POST /api/v1/experiments accepts only the specification for manual creation.

```json
{"specification":{"objective":"Measure stopping distance on wet roads","scenarios":[]}}
```

201 Created with Location pointing to the resource. GET /api/v1/experiments/{id} returns the same shape with 200. Initially GET /api/v1/experiments can return an authorized array of these resources.

```json
{
  "id":"b2cd82e1-cd9d-4a29-8082-b3efaf37c750",
  "createdBy":"30c95dc8-393f-4c47-b670-8ae932db0edf",
  "sourceType":"manual","sourceExperimentId":null,
  "status":"DRAFT","failureCategory":null,
  "createdAt":"2026-12-18T09:00:00Z","updatedAt":"2026-12-18T09:00:00Z",
  "specificationVersion":1,"schemaVersion":"schema:experiment@1",
  "specification":{"objective":"Measure stopping distance on wet roads","scenarios":[]}
}
```

PUT /api/v1/experiments/{id} replaces the editable specification. A changed write returns 200 with the full resource, version 2 and refreshed updatedAt. An identical normalized write can return the current resource unchanged.

```json
{"expectedSpecificationVersion":1,"specification":{"objective":"Compare wet-road stopping distances","scenarioFamily":"emergency_braking","scenarios":[{"name":"Wet braking","parameterDefinition":{"speedKmh":{"min":30,"max":70},"friction":{"min":0.3,"max":0.7}}}],"executionPlan":{"variationMethod":"grid","runCount":9}}}
```

Later POST /api/v1/experiments/{id}/validations with `{"specificationVersion":1}` on the original Draft before editing. A completed negative assessment returns 200, status stays DRAFT. Illustrative abbreviated response below shows one violation. Production must include **all** violations and the three full 64-hex hashes specified in section 5.

```json
{
  "id":"01aa403a-2bec-4d0c-9447-7324f780fec3",
  "experimentId":"b2cd82e1-cd9d-4a29-8082-b3efaf37c750",
  "specificationVersion":1,"schemaVersion":"schema:experiment@1",
  "constraintSetVersion":"constraints:example@1",
  "isValid":false,"validatedAt":"2026-12-18T09:01:00Z","supersededAt":null,
  "violations":[{"fieldPath":"/scenarios","violatedRule":"minItems","message":"Supply at least one scenario."}]
}
```

Run schema checks first, then adapter constraints only on schema success. Pin both definitions before evaluating. Missing definitions or unavailable checks must block promotion, never produce a pass. Return isValid true only after both pass with an empty violations array. Keep stale results historical and return 409 on a concurrent edit.

Later POST /api/v1/experiments/{id}/approvals accepts e.g. `{"specificationVersion":3,"decision":"reject","comment":"Revise speed range"}` on a validated version. Return 201 with the recorded decision, server actor/time, bound version/hash and resulting Experiment state. An approve decision would require the full queue gate.

Preserve the FastAPI envelopes. Use 401 for absent/invalid identity, 403 for denied action, 404 for missing resource, 409 for stale version or illegal transition, 422 for malformed requests and 503 for unavailable dependencies. Avoid leaking submitted secrets in validation details.

```json
{"status":"http_error","detail":{"code":"version_conflict","experimentId":"b2cd82e1-cd9d-4a29-8082-b3efaf37c750","requestedVersion":1,"currentVersion":2}}
```

```json
{"status":"http_error","detail":{"code":"invalid_transition","experimentId":"b2cd82e1-cd9d-4a29-8082-b3efaf37c750","currentState":"DRAFT","requestedState":"QUEUED"}}
```

```json
{"status":"validation_error","detail":[{"loc":["body","specification","objective"],"type":"missing","msg":"Field required"}]}
```

## 5. Minimum PostgreSQL design

Proposed physical refinement of 02A. UUID primary keys unless a composite key is stated. Columns required except ? (nullable). Use timestamptz for instants, JSONB for structured content, restrict deletion of referenced history and index referencing keys and chronological reads.

| Stage and entity | Keys, relationships and constraints |
| --- | --- |
| Prerequisite · User | Stable user_id, trusted identity mapping and role. One user creates 0..N Experiments. Reuse an approved identity store if available. No local credential scheme assumed. |
| Draft · Experiment | experiment_id, created_by FK User, source_experiment_id? self FK (0..1 source, many derivatives, no self-link), source_type, status, failure_category?, specification_version ≥ 1, created_at, updated_at ≥ created_at. Check enum membership. |
| Draft · ExperimentSpecificationVersion (recommended, pending decision) | PK (experiment_id FK, specification_version), schema_version, specification JSONB object, specification_definition_hash, created_at, actor_id FK User for engineer saves. Exactly 1..N immutable rows per Experiment. Deferred composite FK from Experiment to its current row allows atomic initial insertion. Keep objective, family, driving agent, path, variation and planned count in this snapshot, projecting ERD fields without a second writable copy. |
| Draft · AuditEvent | event_id, experiment_id? FK, specification_version?, actor_id? FK User, actor_type, actor_identity, event_type, event_details JSONB, occurred_at. Many per experiment or actor. Require version FK for version-scoped events, both scope fields null outside lifecycle. Record untrusted requested versions in details. System actors retain identity without a user FK. |
| Structured scenario management · Scenario | scenario_id, experiment_id FK, specification_version with composite version FK proposed, name, scenario_family, parameter_definition JSONB, speed_min/max?, friction_min/max?, created_at. 0..N owned per version. Paired numeric bounds ordered when present. Require applicable ranges for complete braking plans. Derive from snapshots, avoiding independent edits. Defer rows while Drafts only embed values. |
| Validation · ValidationResult | validation_id, composite version FK, specification_definition_hash, schema_version, constraint_set_version, schema_definition_hash, constraint_definition_hash, is_valid, violations JSONB array, validated_at, superseded_at?. 0..N attempts per version. Require an empty array iff valid. Match specification hash against the version, via composite unique target and FK or transactional check. |
| Decisions · Approval | approval_id, composite version FK, specification_definition_hash, approver_id FK User, decision, comment?, decided_at, superseded_at?. 0..N decisions per version and user. Restrict to approve/reject. Partial uniqueness for one unsuperseded positive approval per Experiment. |
| Generation · ScenarioInstance | instance_id, scenario_id FK, instance_number, speed_value?, friction_value?, parameter_values JSONB. 0..N per scenario, unique (scenario_id, instance_number). Require concrete values applicable to the family at generation. |

All definition hashes are SHA-256 over agreed canonical content, stored as 64 lowercase hex characters. Freeze normalization, numeric representation, ordering and schema identifiers with fixtures. Hash the complete specification including scenario inputs, excluding lifecycle and server bookkeeping. Never reuse a definition identifier for changed content.

**Storage decision.** The supplied ERD stores current values with version numbers and hashes. The SRS does not require retention of every snapshot. For the absolute minimum, retain current specification JSONB, schema ID and hash on Experiment, plus identity and AuditEvent. Under that option historical version references are logical, with only an Experiment FK and no reconstruction from hashes. Prefer the version table for enforceable references and reviewable history if retention is approved. No Run, simulator or analysis tables are needed for Draft persistence.

## 6. Engineering Agent boundary

`backend/app/modules/agents/engineering_agent/` compiles a LangGraph state workflow from understand_request through plan_experiment, validate_plan and prepare_mock_scenario. Planning is deterministic. The final node skips invalid plans. Pydantic forbids extra draft fields, requires a structured ScenarioDraft, nonempty finite value lists, metrics and 1–10,000 runs. tools.py checks objective, metrics and budget. Its valid/errors consistency check has no schema or adapter evidence. create_scenario returns an in-memory UUID4. run_simulation denies unapproved calls and raises NotImplementedError even when approved.

Future handoff, leaving this graph unchanged:

1. An application adapter reads the proposal, discards mock_scenario_id even when syntactically valid, and presents editable inputs to the engineer. No graph database session, SQL, approval credentials or execution permission.
2. Map objective, number_of_runs → executionPlan.runCount and scenario description to owned input. Preserve discrete speed_kmh and friction_coefficient values until an explicit mapping is reviewed. Lists do not imply a continuous interval or Cartesian run count. Resolve weather, traffic, road surface, metrics and missing configuration visibly. Reject unsupported mappings or request completion. Never silently discard constraints.
3. On explicit save, the authenticated application submits through the Experiment API with verified AI provenance. Only the server allocates persistent IDs. Apply identical deterministic validation to manual, AI, Red-Team and follow-up content. A bounded revision based on field paths/rules is a new version. No graph pass can queue a proposal.

## 7. Security and transaction boundaries

- Enforce authenticated Studio/API access and resource permissions server-side. Resolve the acting principal and human engineer role from trusted credentials. Reject client author, approvedBy, approvedAt, status, validation flags and forged provenance. CORS and demo identity are insufficient.
- Show the exact validated content and result before a decision. Lock the Experiment or use a conditional update checking state and version. Recheck current hash, unsuperseded passing validation, applicable rule versions and human permission. Atomically insert decision, change state and append audit. Deny and log automated approvals even with a valid agent identity.
- On an allowed edit, compare expected version, append changed content, supersede old validation and approval, reset to DRAFT and append events in one transaction. Serialize against dispatch. Once dispatched, preserve history and use a linked Draft. Rejection invalidates validation and returns to Draft without manufacturing a content change. A future execution gate must independently recheck authorization and exact approved content.
- Keep append-only chronological actor, action, UTC time, experiment/version, decision/reason and transition details. Include creation, edits, validation, supersession, approvals, rejections, denials, agent calls and later execution events. Persist denial events even when the mutation rolls back. Exclude credentials and sensitive payloads. Fail closed if required audit evidence cannot be committed.

## 8. npm vulnerability analysis

Read-only `npm audit --json` in frontend on the audit date returned exit 1 with **two package findings** (one high, one moderate). Manifest and lock show one production dependency chain:

`frontend → react-router-dom ^6.30.0 (locked 6.30.6, direct, moderate) → react-router 6.30.6 (exact, transitive, high)`

The DOM wrapper inherits the router finding. Four advisories underlie the two npm entries.

| Router issue | Affected range | First patch |
| --- | --- | --- |
| [Backslash open redirect in links/navigation](https://github.com/advisories/GHSA-wrjc-x8rr-h8h6), moderate | ≥6.0.0 and <7.18.0 | 7.18.0 |
| [SSR hydration constructor injection](https://github.com/advisories/GHSA-337j-9hxr-rhxg), moderate | ≥6.4.0 and <7.18.0 | 7.18.0 |
| [Tab bypass in redirect paths](https://github.com/advisories/GHSA-7m2v-44vx-v55w), moderate | ≥6.4.0 and <7.18.3 | 7.18.3 |
| [Trailing-slash route matching denial of service](https://github.com/advisories/GHSA-x8j4-g9rr-8j87), high | ≥6.0.0 and <7.18.3 | 7.18.3 |

The Vite app uses createBrowserRouter. No SSR hydration path was identified. Browser route matching is relevant. Redirect exposure depends on untrusted destinations reaching navigation helpers. No exploitability test was performed. Restrict navigation to known internal routes and bound abnormal URL lengths at ingress pending remediation. These measures cannot clear the advisories.

**No published non-breaking v6 fix identified.** npm proposes react-router-dom 7.18.8 and flags a major change. Do not override the exact nested dependency. Seek separate approval for a paired v7 migration. Check runtime and peer compatibility, route resolution, redirects, deep links, back/forward behavior and Studio draft navigation. Review lockfile changes and rerun clean install, audit, lint, build and route tests. No fix command, dependency upgrade or lockfile edit was performed.

## 9. Implementation sequence

1. Freeze Draft contracts and executable examples (Task 02 below).
2. Resolve identity and retention. Establish metadata, reviewed Alembic revisions and isolated PostgreSQL integration tests for transaction rollback, history and competing edits.
3. Implement authenticated manual create/list/detail/replace with audit and version conflict handling. Test authorization and forged server fields. Keep all results Draft.
4. Integrate Registry and Studio using dedicated DTO mapping and independent loading. Test missing services, stale edits and reload persistence.
5. Add structured scenarios and immutable schema/constraint definitions, then deterministic result persistence and stale-validation tests. Enable VALIDATED only when both checks are available.
6. Add reviewed agent handoff and human decisions with denial, supersession and race tests. Schedule generation and execution separately. Handle router remediation on an independent approved change.

## 10. Decisions requiring approval

- Confirm submission revision, provisional v1 replacement authority, optional display name, origin tokens and Draft completeness rules.
- Approve snapshot retention/access, canonical serialization, version increments for display edits and scenario ownership versus library references.
- Confirm configuration schemas, supported parameter units/variation, discrete values, metrics, constraint registry and policy when definitions change.
- Select identity mapping, resource visibility, approval role and audit retention. Confirm OD-12 transitions and pre-dispatch edit/withdrawal semantics.
- Approve or decline the separate React Router major migration.

### Recommended Task 02 — Draft contract and conformance tests only

After contract approval, define JSON Schema 2020-12 for manual create, full Draft replacement with expected version, Draft response and existing error envelopes. Add matching Pydantic request/response DTOs and separate TypeScript wire types. Keep the UI Experiment and graph schemas unchanged. Document field ownership and proposed endpoints. Share valid and invalid JSON fixtures across schema and DTO tests with explicit UUID/date-time format checks. Cover empty scenarios, blank objective, unknown fields, wrong nullability, forged lifecycle/actor fields, invalid versions and malformed timestamps. Verify JSON aliases, schema IDs, backend pytest/Ruff and frontend type-check/build/lint. Require consistent fixture outcomes and a clean unrelated diff. Exclude database work, routes, live UI switching, domain validation, approvals, graph changes and dependency upgrades.
