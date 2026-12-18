# Red-Team Design Decisions and Open Questions

This record separates implementation facts from recommendations. It does not create approvals. No production Red-Team API, schema, simulator integration, safety threshold, or RQ-02 method is approved by the earlier design documents. The current internal study classification and open governance decisions are retained in the [research methodology](../../../research/red_team_poc/docs/EXPERIMENTAL_METHODOLOGY.md).

## Implemented choices (code facts, not production approvals)

- The backend PoC is a package under `backend/app/modules/agents/red_team/`, with domain, algorithms, application, infrastructure, and tests. This directory placement does not mean it is exposed as a platform service.
- The research PoC implements Random, Grid, GPC uncertainty, and GPC boundary strategies over two synthetic three-class benchmarks. GPC uses a seeded fixed-pool LHS warm-up and an eligible-label gate. These algorithm choices are implemented for internal synthetic development; OD-03 remains open for production.
- The local execution adapter evaluates a synthetic oracle. Synthetic outputs are not vehicle classifications, simulator evidence, or production RQ-02 validation.
- The workflow records candidate sequence, outcomes, attempt-budget use, and termination. The research runner emits files; there is no durable product session store.
- The final 720-trial study preserves common observation-only and native workflow scoring. It is exploratory and remains classified **“Internal synthetic development study — formal research protocol approval pending.”**
- The frontend includes mock and live-request code for a Safety Boundaries view. The client’s GET/PATCH paths are not registered backend endpoints.

## Proposed architecture recommendations (not accepted decisions)

| Recommendation | Rationale | Consequence if accepted |
|---|---|---|
| Keep Red-Team as a modular backend capability and a replaceable pure strategy layer. | Separate selection logic from workflow, canonical entities, and execution infrastructure. | Use shared platform services through reviewed interfaces; do not create an independent microservice or simulator client without a demonstrated need. |
| Keep canonical Experiment, Scenario, Run, Evaluation, and Engineering Memory ownership with their respective domains. | Avoid duplicate identities, lifecycle, and evaluation truth. | Red-Team stores references and its own search/review history; it does not mint substitute platform records. |
| Let Evaluation Engine own authoritative safety labels and predicates. | A search model or boundary estimate is not a safety classifier. | Use predictions only for selection; keep observed evaluation classes and derived estimates visually and structurally distinct. |
| Require bounded configuration, reproducible proposal history, and explicit budget/termination provenance. | Supports audit, recovery, and study reproducibility. | Freeze failure, retry, cancellation, and reference-run accounting before a production study. |
| Keep actor authorization separate from UI state; distinguish execution approval from post-result promotion/reuse. | A UI action cannot enforce security, and the two decisions have different meanings. | Implement authenticated, durable, auditable decisions only after product policy is approved. |
| Do not require LangGraph or persist fitted model state by default. | The search selector is a bounded algorithm; no current recovery/scale need establishes either dependency. | Revisit orchestration/artifact technology only for a measured requirement. |
| Use a synthetic evaluator only for a clearly labeled feasibility/algorithm PoC. | It permits isolated development without claiming vehicle evidence. | Keep synthetic outputs out of production claims and RQ-02 evidence. |

### Method distinctions carried forward from the research plan

- RQ-02 is a boundary-estimation comparison, not global KPI optimization. Bayesian optimization is not a substitute for mapping class regions.
- The implemented PoC uses GPC because its test outputs are categorical. A regression model would require a separately approved, meaningful continuous evaluator output and threshold. Neither choice establishes the production method; OD-03 remains open.
- Random and Grid are represented in the synthetic study. The source SRS's random/grid comparison does not approve an additional Sobol or other baseline; OD-04 controls optional arms.
- One-dimensional boundary bisection depends on a valid bracket and monotonicity and cannot alone cover a two-dimensional curved or disconnected boundary. It remains a possible later diagnostic, not an adopted method.
- A finite dense grid is a study reference, not exact continuous truth; production density and its evaluator-backed construction are subject to OD-09.

## Deferred design decisions

The following decisions need the appropriate project owners and/or supervisor before production integration:

- Session parent/context: experiment versus study record, one-to-many cardinality, repeated strategy/seed trial representation, and canonical IDs.
- API resources, versioning, DTO shape, errors, concurrency/idempotency, asynchronous updates, cancellation, and stale-review behavior.
- Persistence schema and migration; which metadata is relational versus versioned configuration; result/evidence storage and retention.
- Candidate decision event model, reviewer roles, authorization policy, approval scope, revocation/correction, and audit ownership.
- Execution retry, run-to-candidate mapping, fault/NOT_EVALUABLE handling, and budget accounting.
- Scenario parameter capabilities, units, verified physical bounds, and CARLA friction controllability.
- Evaluation predicates, metric semantics, class provenance, and evidence requirements.
- Estimator and RQ-02 boundary error; missing/disconnected transitions; reference density; statistical method and confirmatory acceptance criteria.
- Engineering Memory admission/retention and how its FR-101 requirement aligns with Master Plan sequencing.
- Whether production needs a serialized model checkpoint, artifact store, or additional orchestration framework.

## Governance decisions remain open

- **OD-01 — open:** Product classification and formal applicability/approval of supplementary research scope.
- **OD-09 — open:** study parameter, budget, seed, repetition, reference-grid, threshold, and accounting freeze.
- **OD-10 — open:** boundary error measure and statistical analysis.

Related unresolved items from the project SRS include OD-03 (algorithm/estimator), OD-04 (optional additional baseline), OD-07 (physical parameter feasibility), OD-16 (Engineering Memory), OD-17 (Evaluation predicates), and OD-23 (approval mode). The completed synthetic study does not close any of these decisions. It is not to be represented as formally approved confirmatory research, production RQ-02 validation, or real-world vehicle safety evidence.

The Master Plan places Red-Team in Phase 8, dependent on Phases 3–5, and describes Phase 7 Engineering Memory as an improvement to candidate selection. The SRS separately makes storing completed searches in Engineering Memory a requirement (FR-101). Memory may be optional as a source of prior search context while still being required for satisfying FR-101. The owner must decide whether Phase 8 supplies the minimum compliant write, depends on Phase 7, or follows another approved sequence; this record does not resolve the conflict.

## Roadmap after decisions and dependencies

1. Resolve project/research scope and the applicable OD decisions; identify owners and approval evidence.
2. Finalize shared domain vocabulary, API contracts, canonical Experiment/Scenario/Run lifecycle, parameter capability checks, and Evaluation output semantics.
3. Deliver the ordinary Simulation Hub/simulator and baseline Driving Agent path plus versioned Evaluation and evidence before claiming production search results.
4. Decide Engineering Memory, durable approval/audit, persistence, failure/retry, budget, async lifecycle, and retention behavior.
5. Connect Red-Team to approved shared services and connect the frontend only after its contracts and security behavior are agreed.
6. Freeze and execute a matched real-simulation RQ-02 protocol only after required approvals and dependencies are complete.

This roadmap is guidance, not authorization. Do not start production integration or visualization from this record alone.
