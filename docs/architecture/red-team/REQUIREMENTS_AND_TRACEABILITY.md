# Red-Team Requirements and Traceability

This is a source-to-code traceability view, not an approved requirements baseline. Requirement IDs and intent below follow the project SRS as recorded in the prior source reconciliation; the SRS and proposal are referenced in the sibling `TwinlabAI-Arch-workspace` and are not copied into this repository. The Milestone 6 file inspected there was a generic template, not a signed Red-Team acceptance specification. “CNF” or “Must Have” in that source does not mean implemented or supervisor-approved; OD-01 leaves the Product/research supplement unresolved.

## Status definitions

- **PoC implemented**: behavior exists in the isolated synthetic backend and tests; this does not satisfy production integration requirements.
- **Partial**: a synthetic or UI slice exists, with required authoritative platform behavior missing.
- **Not implemented**: no matching implementation was found in the current product/backend path.
- **Open/optional**: the SRS leaves scope or method unresolved; no requirement is invented here.

## Functional traceability

**Applicability:** FR-96–FR-103 describe the product workflow and therefore apply to a future production capability; their appearance in this internal synthetic PoC does not make the PoC a formal acceptance milestone. FR-132–FR-134 belong to the supplementary RQ-02 evaluation harness, whose applicability remains subject to OD-01 and later production simulator/evaluator readiness. FR-135 is optional unless OD-04 approves it. This internal development study is not a supervisor-approved acceptance or confirmatory protocol.

| ID and source | Requirement intent | Source status / scope | Current implementation and evidence | Remaining work |
|---|---|---|---|---|
| US-12 / UC-07; FR-96 | Accept a bounded Red-Team request with scenario family, parameter space, budget, and strategy settings. | FR-96 marked CNF, Must Have in SRS. | **Partial, PoC only:** `SessionConfig` captures a synthetic benchmark, space, budget, seed, and strategy; no production request API or canonical scenario context. See [`domain/`](../../../backend/app/modules/agents/red_team/domain/) and [`service.py`](../../../backend/app/modules/agents/red_team/application/service.py). | Approve session context and API contract; integrate canonical Scenario/Experiment services. |
| US-12 / UC-07; FR-97 | Propose candidates only within the requested parameter space. | FR-97 marked CNF, Must Have. | **PoC implemented:** candidate space and workflow validation enforce configured bounds; see `domain/`, `algorithms/sampling.py`, and `tests/test_red_team_poc.py`. | Reuse authoritative scenario capability/schema validation in production and retain validation provenance. |
| US-12 / UC-07; FR-98; OD-03 | Choose later candidates using outcomes from earlier evaluations. | FR-98 is PRC in the recorded SRS; OD-03 open on method/model. | **PoC implemented:** sequential strategies receive prior observations; GPC strategies use eligible synthetic labels. See `algorithms/` and workflow tests. | Approve production search method and Evaluation Engine inputs; validate against real workflow. No particular method is authorized by FR-98 alone. |
| US-12 / UC-07; FR-99 | Execute/evaluate accepted candidates through ordinary Experiment, Simulation Hub, and Evaluation Engine lifecycle. | FR-99 marked CNF, Must Have. | **Not implemented:** current execution adapter is local synthetic code (`infrastructure/execution.py`). FastAPI registers health only (`backend/app/api/v1/router.py`). No Red-Team Run/Hub/Evaluation integration. | Build only after shared services/contracts and evaluator are available; do not treat synthetic execution as satisfying FR-99. |
| US-12 / UC-07; FR-100 | Stop when budget is exhausted and record termination reason. | FR-100 marked CNF, Must Have. | **PoC implemented:** workflow accounts execution attempts and returns termination metadata; records are files/in-memory, not durable product state. | Define production retry, fault, cancellation, and budget policy; persist terminal state. |
| US-12 / UC-07; FR-101; OD-16 | Store search configuration, candidates, outcomes, and termination in Engineering Memory. | FR-101 marked CNF, Must Have; OD-16 leaves admission/retention open. | **Not implemented:** no Engineering Memory integration. Research artifacts are files, not Memory records. | Resolve Phase 7/Phase 8 sequencing and Memory admission, provenance, retrieval, and retention; integrate approved service. |
| US-14 / UC-07; FR-102; OD-03/OD-17 | Estimate SAFE/WARNING/FAILURE regions over speed–friction from classified runs. | FR-102 marked PRC, Must Have; algorithm and predicates open. | **Partial, synthetic only:** PoC labels and boundary estimators use synthetic domains, not speed/friction vehicle data or Evaluation Engine classes. See `infrastructure/synthetic/` and `application/estimation.py`. | Version authoritative Evaluation predicates and parameter semantics; approve estimator and evidence handling. |
| US-14 / UC-07; FR-103 | Display classified runs and estimated boundary in Safety Boundaries view. | Must Have in SRS; confirm exact row status against source before interpreting approval. | **Partial, UI demonstration:** page and plot exist; mock data/static overlay and unserved client assumptions do not constitute evidence-backed production display. See `frontend/src/features/safety-boundaries/` and `workspaceService.ts`. | Serve approved API data, show canonical run/evaluation links and distinguish observed labels from estimates/predictions. |
| US-22 / UC-10; FR-132 | Compare adaptive Red-Team with random and grid under matched speed/friction, simulator, Driving Agent, and budget, with repeated seeds. | CNF, Must Have within supplementary evaluation harness; supplement pending OD-01. | **Partial, synthetic study only:** the original study compares four strategies and a separate extension adds two space-filling strategies. Neither uses the TwinLab simulator, Driving Agent, or Evaluation Engine; this does not satisfy production RQ-02. See [study methodology](../../../research/red_team_poc/docs/EXPERIMENTAL_METHODOLOGY.md). | Confirm OD-01; later execute only under an approved matched real-simulation protocol. |
| US-22 / UC-10; FR-133 | Produce a dense-grid reference from classified runs. | CNF, Must Have within the supplementary evaluation harness. | **Partial, synthetic only:** the research PoC uses independent synthetic reference contours/holdout; not an evaluator-backed real-simulation grid. | Define density under OD-09 and build reference from the approved evaluator/simulator path, isolated from adaptive training as protocol requires. |
| US-22 / UC-10; FR-134; OD-10 | Report boundary-estimation error against reference and runs used. | CNF, Must Have; exact measure and inferential method unresolved under OD-10. | **Partial, exploratory synthetic diagnostics:** common/native scores and attempts are reported for the internal study; this does not freeze or approve the RQ-02 measure or statistical analysis. | Resolve metric, transition/missing-estimate treatment, run accounting, and inferential method; report per-trial evidence. |
| US-22 / UC-10; FR-135; OD-04 | Allow another strategy as an optional comparison baseline. | Optional unless OD-04 approves inclusion in RQ-02. | The synthetic PoC now has six strategies across two separate studies, but that does not resolve which arms are required for production RQ-02. | Supervisor decision under OD-04; do not infer approval from PoC implementation. |

## Approval, domain, and evidence constraints

| Source / ID | Intent | Current status and evidence | Outstanding work |
|---|---|---|---|
| SRS UC-07; OD-23 | Interactive candidate accept/reject; study-plan approval may be an alternative. | The PoC has a local review callback. The UI has mock/live candidate decision behavior. Neither is authenticated, durable production authorization. | Decide per-candidate versus bounded study-plan approval; define actor, scope, authorization, audit, and revocation. Rejected candidates must not execute. |
| SRS OD-07; AS-04 | Verify road-friction controllability, physical ranges, and hazard definition. | No production CARLA capability or verified friction range in this repository. Synthetic normalized `[0,1]` coordinates are not physical parameters. | Verify physical parameter control and ranges with the relevant simulator and supervisor; do not use UI mock axes as requirements. |
| SRS OD-17 | Version Evaluation Engine predicates and failure categories. | No production Evaluation Engine or authoritative predicate implementation is present in the inspected backend. Synthetic oracle classifications are test labels only. | Establish owner, versioning, evidence, inconclusive/fault semantics, and class mapping. |
| SRS OD-16; FR-101 | Engineering Memory record admission and retention. | No implementation; requirement and roadmap sequence need reconciliation. | Decide who stores completed studies, what is retrievable, and retention/access policy. |
| RQ-02 / H2; OD-01 | Compare adaptive boundary discovery to random/grid. | Internal study is synthetic and classified as **“Internal synthetic development study — formal research protocol approval pending.”** | Obtain written scope/classification approval before describing any real study as confirmatory or RQ-02 validation. |

The source SRS identifies FR-132–FR-134 as part of a supplementary research evaluation; its applicability is pending OD-01. The M6 template requires project-specific scope, a predeclared measurable criterion, demonstration, and sign-off where applicable, but the supplied file was not a completed project approval. A synthetic PoC cannot by itself satisfy RQ-02.

## Open decisions recorded in project sources

These are unresolved; this document does not approve them:

- **OD-01:** Product classification and applicability/approval of supplementary research scope.
- **OD-03:** search algorithm and boundary estimator; whether the chosen method is a learned model.
- **OD-04:** optional additional active-learning comparison baseline.
- **OD-07 / AS-04:** physical parameter ranges, road-friction controllability, and hazard definition.
- **OD-09:** freeze ranges, budgets, seeds, repetitions, dense-grid density, thresholds, and accounting after pilot.
- **OD-10:** boundary error definition and statistical analysis.
- **OD-16:** Engineering Memory admission/retention and dependency sequencing against FR-101.
- **OD-17:** versioned safety predicates and failure categories.
- **OD-23:** granularity and scope of candidate versus study-plan approval.

Other production contract questions include session/study ownership and cardinality, canonical IDs, retry and fault accounting, API DTOs, async progress, cancellation, idempotency, concurrency, identity/tenancy, privacy, artifact retention, and cross-version replay. Resolve these through the project’s normal requirements/architecture governance; no IDs or approvals are created here.

## Sources and evidence

- Project [SRS](../../../../TwinlabAI-Arch-workspace/01_Project_Requirements/GP_SRS2026_10SWD_.docx) in the sibling architecture workspace: §2.2/US-12, §2.3/US-14 and US-22, UC-07/UC-10, FR-96–FR-103, FR-132–FR-135, §6B/RQ-02, and listed ODs. Page locators and the supplementary approval record were unavailable in the prior source review.
- Graduation [project proposal](../../../../TwinlabAI-Arch-workspace/01_Project_Requirements/GP_10SWD_Proposal2026.pdf): pp. 4–9, RQ2/O5 and §10.1.
- The inspected [Milestone 6 template](../../../../TwinlabAI-Arch-workspace/01_Project_Requirements/Milestone%206%20-POC.docx) was generic and unfilled; it is not a project-specific approval or acceptance record.
- Other reviewed sibling-workspace sources include the Siemens sponsorship proposal, Agents Technology Stack, AI Subsystem Vision/Architecture guide, and architecture reconciliation/gap analysis. They inform target context but do not override the SRS, accepted contracts, or source code. The filenames recorded in the prior reconciliation were `TwinLab_AI_Siemens_Proposal (1).pdf`, `Agents Technology Stack.pdf`, `TwinLab AI — AI Subsystem Vision, Architecture & Implementation Guide.pdf`, `01_TWINLAB_AI_ARCHITECTURE_RECONCILIATION.md`, and `02_TWINLAB_AI_DECISIONS_GAPS_AND_ROADMAP.md` under their `02_Technical_Architecture` and `04_Architecture_Analysis` folders.
- Master Plan: [`docs/development/TwinLab_AI_Development_Master_Plan.pdf`](../../development/TwinLab_AI_Development_Master_Plan.pdf), especially Phase 8 dependencies and Engineering Memory context.
- Current platform boundary: [architecture overview](../overview.md), [deferred risks](../risks-and-deferred-decisions.md), [API interface](../../api/frontend-backend.md), [Simulation Hub boundary](../../integrations/simulation-hub.md), and [contract registry](../../../contracts/README.md). Resource contracts remain provisional.
- Implementation source and tests are linked from [DOMAIN_AND_ARCHITECTURE.md](DOMAIN_AND_ARCHITECTURE.md) and the [research technical reference](../../../research/red_team_poc/docs/TECHNICAL_REFERENCE.md).
- Frontend behavior reviewed in `frontend/src/features/safety-boundaries/`, `frontend/src/services/workspaceService.ts`, and `frontend/src/lib/types.ts`; its DTOs and paths are not backend contracts.
