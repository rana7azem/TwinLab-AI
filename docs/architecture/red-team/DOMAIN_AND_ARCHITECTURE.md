# Red-Team Domain and Architecture

This document separates the implemented synthetic PoC from the proposed production design. The production concepts below are design vocabulary, not an approved schema, API, ERD, migration, or deployment topology. Source behavior is documented in the [research technical reference](../../../research/red_team_poc/docs/TECHNICAL_REFERENCE.md).

## Implemented PoC architecture

The backend package is a layered Python module:

| Responsibility | Current location | Current behavior |
|---|---|---|
| Domain | [`domain/`](../../../backend/app/modules/agents/red_team/domain/) | Candidate, parameter space, session configuration, candidate records, observations, decisions, requests, and results. |
| Algorithms | [`algorithms/`](../../../backend/app/modules/agents/red_team/algorithms/) | Strategy contract, random/grid sampling, GPC model, warm-up, and acquisition functions. |
| Application | [`application/`](../../../backend/app/modules/agents/red_team/application/) | Sequential workflow, local review callback, budget/termination handling, boundary estimation, and reporting. |
| Infrastructure | [`infrastructure/`](../../../backend/app/modules/agents/red_team/infrastructure/) | Local synthetic execution adapter, synthetic oracle, and separate reference geometry. |
| Tests | [`tests/`](../../../backend/app/modules/agents/red_team/tests/) | Bounds, strategies, workflow, estimation, reporting, GPC gate, and scoring behavior. |

The research package [`research/red_team_poc/`](../../../research/red_team_poc/) supplies command-line runners, comparison/holdout tools, pilot analyses, and result artifacts. It calls the backend PoC; it is not a production application layer. The current implementation has no Red-Team HTTP router, Red-Team database model/migration, durable session store, or platform Run integration. The API router registers health endpoints only ([router.py](../../../backend/app/api/v1/router.py)).

### Implemented domain and workflow

- `ParameterSpace` represents finite bounds; a `Candidate` holds a parameter point. Session configuration fixes the selected strategy, budget, seed, benchmark/evaluator versions, bounds, and proposal settings.
- Candidate records preserve sequence, validation/review/execution result, score/rationale/metadata, and budget use. Observations retain actual synthetic evaluator labels and version.
- The workflow requests proposals using previous observations, validates/filter duplicates, applies the local review callback, charges budget before execution, records returned results, and terminates with a reason. Failed and `NOT_EVALUABLE` executions consume attempts; invalid, duplicate, or rejected proposals do not.
- Random, Grid, GPC uncertainty, and GPC boundary strategies operate over the configured synthetic space. GPC uses a fixed seeded LHS warm-up and only acquires after at least 12 eligible observations, all three classes, and at least two observations per class. `NOT_EVALUABLE` does not satisfy the gate or train the model.
- Common boundary estimation uses observed local-neighbor midpoints; GPC can also report a separate native probability-projected estimate. Synthetic reference labels/contours are separate from strategy observations.
- Workflow and study outputs are JSON, CSV, and SVG. The final study is an internal synthetic development artifact; see its [methodology](../../../research/red_team_poc/docs/EXPERIMENTAL_METHODOLOGY.md).

These domain values and workflow are implemented in the PoC. Their names do not establish production entity identity, persistence, lifecycle contracts, or cross-module ownership.

## Proposed production concepts and ownership

| Concept | Intended responsibility | Ownership boundary / status |
|---|---|---|
| Red-Team session | Bounded search configuration, lifecycle, budget, ordered evidence links, and termination. | A useful proposed concept; parent context, cardinality, identity, states, and persistence are undecided. |
| Candidate | Proposed parameter assignment, validation, proposal provenance, review/execution references. | Red-Team owns proposal semantics. A candidate is not a canonical Scenario or Run. |
| Search iteration | Explains the proposal from prior observations and links the result. | Ordered history is necessary for replay; separate persisted entity is conditional on async/retry/query needs. |
| Candidate decision | Records an authorization or later promotion/reuse decision and its actor/scope. | Production approval must be durable and auditable. Execution authorization and post-result promotion are distinct purposes unless an approved policy combines them. |
| Boundary estimate | Versioned derived map/contour from evaluation-classified runs. | Red-Team may derive it; it must not reclassify runs or replace the Evaluation Engine. |
| Model artifact | Optional serialized fitted surrogate. | Not needed by the current PoC; revisit only for a demonstrated persistence/recovery requirement. |

These are conceptual, not approved storage records. Exact attributes, cardinalities, statuses, and API DTOs require shared contract review. Do not duplicate canonical Experiment, Scenario, Run, Evaluation, or Engineering Memory records in Red-Team tables.

## Intended production boundaries (proposed)

- **Experiment and Scenario services** own canonical context, supported parameter definitions, validation, and versions. Red-Team references these records and must not mint mock or substitute IDs.
- **Run service** owns each ordinary execution attempt, immutable configuration snapshot, identity, and status. Candidate retries/multiple runs need an agreed mapping and budget policy.
- **Simulation Hub and adapters** own dispatch, simulator capability, events, telemetry, cancellation, and simulator boundaries. Red-Team must not call CARLA/ROS SDKs or dispatch directly.
- **Evaluation Engine** owns versioned metrics, predicates, class labels, and evaluation evidence. Red-Team consumes completed results; a model prediction or plot is not an authoritative safety label.
- **Engineering Memory** is required by SRS FR-101 for storing completed search context/evidence; admission, retention, and roadmap sequence remain unresolved under OD-16.
- **Identity, authorization, and audit services** must authenticate actors and enforce permissions. A frontend button or the PoC’s local callback is not a production approval gate.
- **Safety Boundaries UI** should display API-backed sessions, evaluations, estimates, and review outcomes. It must not act as the search engine, evaluator, or authorization authority.
- **Engineering Agent** remains a separate agent/module. Red-Team may use approved shared domain services, not merge code or state with it.

## Proposed production lifecycle

1. A user configures a session against an approved experiment/study and versioned scenario parameter space.
2. The backend snapshots validated bounds, strategy, budget, and versions.
3. A strategy proposes a candidate; the backend validates parameter types, bounds, and scenario capabilities.
4. An authorized reviewer approves or rejects execution, unless OD-23 later approves a scoped study-plan approval mode. Rejected candidates never execute under the SRS workflow.
5. Accepted candidates enter the ordinary Experiment/Run workflow and receive canonical IDs.
6. The Simulation Hub dispatches; Run status and simulator events are correlated back to the session.
7. Evaluation produces versioned labels and evidence. Faults and inconclusive results remain distinct from SAFE/WARNING/FAILURE.
8. Red-Team records provenance and budget use, proposes the next eligible candidate, and stops under an agreed budget/cancel/fault policy.
9. A versioned boundary estimate is derived from authoritative classifications. Any promotion/reuse decision is separately auditable.
10. The completed search is retained in Engineering Memory under the approved FR-101/OD-16 policy.

This flow is a target, not implemented behavior. The real Experiment/Run services, Simulation Hub, CARLA/ROS 2 path, baseline Driving Agent, Evaluation Engine, Engineering Memory, and production identity/authorization are not present as Red-Team integrations in the current backend.

## UI integration facts

The frontend route `/safety-boundaries` is implemented as a mock/read-and-review workspace. It shows one active-experiment session shape, summary metrics, plotted points and candidate controls. Its progression diagram and plot overlay are static presentation values; they are not backend search history or an evaluated safety boundary. The client assumes `GET /red-team/{experimentId}` and `PATCH /red-team/sessions/{sessionId}/candidates/{candidateId}`, but these routes are unserved. Live-mode response reconciliation can synthesize a local review state when the server omits a candidate. Do not copy these assumptions into an API contract without review.

## Persistence, security, and provenance boundaries

The production design proposed queryable relational session/lifecycle/decision/run/evaluation metadata, with validated versioned configuration where appropriate and large artifacts in governed object storage. No Red-Team schema or migration exists. Preserve enough provenance to reproduce a search: implementation/strategy versions, seed and PRNG, bounds/parameter schema, proposal order, observed outcomes, canonical Run/Evaluation references, simulator/driver/evaluator/predicate versions, terminal reason, and protocol version. Do not persist transient model internals by default.

The PoC’s “interactive” review is local and sequential; it does not establish actor identity, durable approval, access control, tenancy, revocation, or audit retention. Production security policy, approval granularity, idempotency, concurrency, retry/fault accounting, and data retention require decisions before implementation.
