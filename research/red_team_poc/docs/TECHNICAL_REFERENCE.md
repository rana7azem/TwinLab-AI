# Red-Team Technical Reference

This document describes implemented behavior in the current source tree. It is a synthetic PoC, not the production architecture. Proposed architecture and requirement records remain under [`docs/architecture/red-team/`](../../../docs/architecture/red-team/).

## Package map

Backend implementation is in `backend/app/modules/agents/red_team/`:

| Area | Source | Responsibility |
|---|---|---|
| Domain | [`domain/__init__.py`](../../../backend/app/modules/agents/red_team/domain/__init__.py) | `Candidate`, `ParameterSpace`, `SessionConfig`, `CandidateRecord`, `Observation`, approvals, execution requests, and `SessionResult`. |
| Strategy contract and baselines | [`algorithms/strategy.py`](../../../backend/app/modules/agents/red_team/algorithms/strategy.py), [`algorithms/sampling.py`](../../../backend/app/modules/agents/red_team/algorithms/sampling.py) | Proposal contract; seeded random generator; deterministic grid/lattice selection. |
| GPC and acquisitions | [`algorithms/gpc.py`](../../../backend/app/modules/agents/red_team/algorithms/gpc.py), [`algorithms/gpc_model.py`](../../../backend/app/modules/agents/red_team/algorithms/gpc_model.py), [`algorithms/acquisition.py`](../../../backend/app/modules/agents/red_team/algorithms/acquisition.py) | Observed-label GPC, warm-up, probability ordering, entropy and adjacent-boundary scores. |
| Workflow | [`application/service.py`](../../../backend/app/modules/agents/red_team/application/service.py) | Proposal/validation/review/execution lifecycle, budget, observations, history and termination. |
| Estimation | [`application/estimation.py`](../../../backend/app/modules/agents/red_team/application/estimation.py) | Shared boundary representation, common local-neighbor estimator, probability projection, diagnostic distance. |
| Reporting | [`application/reporting.py`](../../../backend/app/modules/agents/red_team/application/reporting.py) | Workflow JSON, candidate CSV, SVG and overview SVG. |
| Execution port | [`infrastructure/execution.py`](../../../backend/app/modules/agents/red_team/infrastructure/execution.py) | Validated local synthetic execution adapter; no platform Run is created. |
| Synthetic definitions | [`infrastructure/synthetic/oracle.py`](../../../backend/app/modules/agents/red_team/infrastructure/synthetic/oracle.py), [`infrastructure/synthetic/reference.py`](../../../backend/app/modules/agents/red_team/infrastructure/synthetic/reference.py) | Versioned three-class fixtures and independent reference geometry/classification. |
| Tests | [`tests/test_red_team_poc.py`](../../../backend/app/modules/agents/red_team/tests/test_red_team_poc.py) | Bounds, strategies, workflow, estimator, reporting, GPC gate and comparison-scoring regressions. |

Research code remains under `research/red_team_poc/`. `run_study.py` provides benchmark and interactive CLI modes; `run_adaptive_comparison.py` runs paired comparisons and the protected final-study mode; `holdout.py` builds/scorers independent post-search holdouts. The three analysis scripts are documented in the README. Nothing in `research/` is imported as a production application layer.

## Domain and workflow

`Candidate` stores two coordinates. `ParameterSpace` owns finite increasing bounds and a version. `SessionConfig` fixes strategy, budget, seed, benchmark/evaluator versions, optional label-noise probability, bounds, and proposal controls. Each `CandidateRecord` stores its one-based proposal sequence, validation/review/execution outcome, budget flag, score, rationale, strategy metadata, and error. `Observation` pairs an execution sequence and candidate with its actual evaluator classification and version. `SessionResult` retains ordered candidates, observations, event transitions, review records, the native boundary estimate, termination reason, and consumed budget.

`RedTeamWorkflow` repeatedly asks the strategy for a proposal with prior observations and an available candidate pool. It validates bounds, filters duplicates, applies the local review callback, charges budget immediately before adapter execution, and records actual returned labels. Interactive review is a local PoC gate only. Invalid, duplicate, and rejected candidates do not consume execution budget. A failed execution or `NOT_EVALUABLE` outcome consumes a unit. Exceptions terminate the workflow with a recorded failure. No retry service or persistence is implemented.

## Search strategies

### Random Search

Uses a `random.Random(seed)` generator and uniform draws inside configured bounds. Candidate order is reproducible for fixed code, bounds, and seed. The workflow suppresses duplicate candidate keys; the underlying continuous sampler does not guarantee no duplicate draws.

### Grid Search

Builds a deterministic near-square or configured `(nx,ny)` lattice. For a requested count, the sampler selects a deterministic subset/traversal. Seed does not alter the resulting grid. Repeating seeds at the same benchmark and budget repeats the same trajectory.

### Sobol Search

`SobolSearchStrategy` is the non-adaptive `sobol-scrambled-prefix-v1` implementation in `algorithms/strategy.py`. It uses SciPy `qmc.Sobol(d=2, scramble=True, rng=default_rng(seed))`, generates the smallest power-of-two design at least as large as the requested budget, scales it into the configured bounds, then evaluates only the requested prefix. Budgets 20, 40 and 60 generate 32, 64 and 64 points respectively; unused points do not consume workflow budget. A truncated prefix does not retain all complete power-of-two balance guarantees. Recorded metadata includes seed, scrambling, requested budget, generated size, sequence index and rationale. Candidate ordering does not inspect observations or labels.

### Standalone Latin Hypercube Search

`LatinHypercubeSearchStrategy` is `latin-hypercube-scrambled-qmc-v1`. It creates exactly one SciPy scrambled two-dimensional LHS design at the requested budget using `default_rng(seed)`, scales each point to bounds and proposes that fixed order. It uses no optimization and does not regenerate the design per proposal. Each dimension has one sample per equal-width stratum; independently generated designs for different budgets are not necessarily nested. The existing GPC warm-up sequence is unchanged and remains a separate phase within adaptive GPC.

### GPC model

`GaussianProcessClassifierModel` uses scikit-learn `GaussianProcessClassifier`, one-vs-rest multiclass handling, class order SAFE/WARNING/FAILURE, min-max coordinate normalization, and fixed `random_state`. The kernel is `ConstantKernel(1.0, (1e-3, 1e3)) * RBF([0.25, 0.25], (0.03, 2.0))`, optimized with `fmin_l_bfgs_b`, zero extra restarts, `max_iter_predict=100`, and `n_jobs=1`.

### LHS warm-up and eligibility gate

Strategy version `gpc-active-v4.1-stratified_latin_hypercube-low-sample-gate` begins with a seeded 12-point stratified Latin-hypercube sequence from the configured candidate pool. If execution failures remove planned points or the gate remains unmet, maximin coverage selects another available point. The sequence is stable even as the workflow removes candidates from its remaining pool.

Acquisition requires all three eligible classes, at least 12 SAFE/WARNING/FAILURE observations, and at least two observations per class. `NOT_EVALUABLE` is recorded and budgeted but does not count toward the gate or GPC fit. No class is fabricated. Before the gate, probability prediction is unavailable and proposal metadata records the warm-up reason, class counts, missing classes, and eligible training sequences. Afterward, models are refit from the ordered eligible observations for each adaptive proposal. The reliability marker is not probability calibration or a confidence guarantee.

### Acquisition rules

- **Uncertainty:** predictive entropy `-Σ pᵢ log(pᵢ)`.
- **Boundary-focused:** `p(SAFE)p(WARNING) + p(WARNING)p(FAILURE)`.

Only unevaluated candidate-pool points are scored. Equal scores are resolved deterministically by coordinates. Candidate records contain selected score, rationale, model version, training sequence IDs, class counts, reliability and acquisition metadata where applicable. Model predictions select candidates; the synthetic adapter’s actual label becomes the observation.

## Synthetic evaluator and references

The parameter space is normalized `x1,x2 ∈ [0,1]`. The linear oracle (`synthetic-regions-v1`) classifies `z=x1+0.7*x2` using thresholds 0.70 and 1.15. The nonlinear oracle (`synthetic-concentric-regions-v1`) classifies squared radius from `(0.5,0.5)` using thresholds 0.08 and 0.16. Both use the shared enum `SAFE`, `WARNING`, `FAILURE`, and `NOT_EVALUABLE` for execution outcomes. Label flips are optional and seeded; the final study set noise to zero.

Oracle code is isolated in `infrastructure/synthetic/oracle.py`; independent labels and reference contours are in `reference.py`. Search and the common estimator do not import reference labels. Research scoring accesses the reference after workflow completion.

## Boundary representation and estimation

`BoundaryEstimate` uses `boundary-point-cloud-v1`, transition names `SAFE_WARNING` and `WARNING_FAILURE`, input candidate sequence IDs, and points with coordinates and optional score.

The **common** `observed-local-neighbor-midpoints-v2` estimator considers each evaluable observation’s three nearest labeled neighbors and adds unique midpoints only for adjacent classes. It sees observations only. Sparse or poorly distributed samples can yield an empty transition or a rough point cloud.

The **native GPC** `gpc-adjacent-class-probability-v1` ranks remaining pool points separately by SAFE×WARNING and WARNING×FAILURE probability products, retaining up to 32 top points per transition. It is a model-projected estimate, not the common estimator. The native estimator is preserved for secondary reporting; do not conflate its error with primary common error.

`diagnostic_symmetric_nearest_distance` averages directed nearest-neighbor distances between sampled reference and estimate points over transitions. It returns `None` if a required reference or estimate transition is empty. This normalized synthetic diagnostic is not a physical metric or approved production RQ-02 measure.

## Serialization and research artifacts

`reporting.py` writes:

- **Workflow JSON:** config, version, candidates and metadata, transitions, decisions, observations, native estimate and termination.
- **Candidate CSV:** sequence, coordinates, validation/review, execution status, classification and budget flag.
- **SVG:** observed labels, native estimate, and synthetic reference geometry.

The adaptive comparison runner adds a per-trial metrics JSON with common/native estimates and errors, discovery, holdout metrics, attempt/class counts, warm-up/adaptive counts, runtimes, convergence-warning counts, configuration, and unavailable reasons. The final-study directory additionally has a provenance manifest, six cell summaries, `final_trials.csv`, and `final_summary.json`. See [EXPERIMENTAL_METHODOLOGY.md](EXPERIMENTAL_METHODOLOGY.md) for interpretation and [README.md](../README.md) for file locations.

The protected extension runner (`run_space_filling_extension.py`) reuses the same trial pipeline and writes the two added strategy arms to a separate staging/final tree. The extension has its own manifest and per-trial metrics, workflow JSON, candidate CSV and SVG. `visualization/src/space_filling_extension.py` validates both datasets and their trial identities, then creates combined six-strategy exploratory summaries and figures without rewriting original records.

Intermediate GPC probability vectors and dense acquisition maps are not stored for every iteration. They can be reconstructed by replaying the recorded observation order, exact model configuration and seed, fixed candidate pool, and remaining candidates. Confusion matrices can be derived from holdout predictions and reference labels after search; they are not stored as raw matrices.

## Tests, dependencies, and extension points

Backend package discovery includes `app*`; package `__init__.py` files are present. Python 3.12 and backend optional extra `red-team-ml` provide the supported GPC environment. `backend/pyproject.toml` configures pytest to collect both backend tests and Red-Team module tests. Install/test commands are in the README.

Current tests exercise data bounds, reproducibility, attempt accounting, approval gates, failures, GPC class/probability ordering, warm-up sequence and gate, common/native scoring separation, output protection, and serialization. They do not validate vehicle safety, production integration, statistical superiority, or probability calibration.

Future extension points are the strategy protocol, execution adapter boundary, independent reference/holdout tooling, and reporting/replay consumers. Production APIs, database models, migrations, simulator adapters, Evaluation Engine predicates, and visualization application are **not implemented** in this PoC. Proposed target architecture remains separately documented under `docs/architecture/red-team/`.
