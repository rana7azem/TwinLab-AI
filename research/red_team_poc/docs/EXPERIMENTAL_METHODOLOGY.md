# Synthetic Red-Team Experimental Methodology

> **Study status:** Internal synthetic development study — formal research protocol approval pending. OD-01, OD-09, and OD-10 remain open. This record does not constitute supervisor approval, production RQ-02 validation, or vehicle-safety evidence.

This document describes the implemented methodology of the completed 720-trial study. Earlier pilots and proposals are distinguished below; they must not be confused with the final configuration or treated as the confirmatory protocol.

## Final study design

The study compares four complete search-strategy packages:

1. Seeded Random Search.
2. Deterministic Grid Search.
3. GPC predictive-entropy sampling.
4. GPC adjacent-class boundary-probability sampling.

The two synthetic benchmarks are versioned linear bands (`synthetic-2d-v1`) and concentric regions (`synthetic-nonlinear-2d-v1`), over `x1,x2 ∈ [0,1]` with noise probability 0.0. The authoritative definitions are in [`oracle.py`](../../../backend/app/modules/agents/red_team/infrastructure/synthetic/oracle.py) and independent reference definitions in [`reference.py`](../../../backend/app/modules/agents/red_team/infrastructure/synthetic/reference.py).

Every strategy/benchmark cell uses budgets 20, 40, and 60 attempts and the same paired seed block 202801–202830. This is 4 × 2 × 3 × 30 = **720 trials**, with at most **28,800 attempts**. The GPC strategies use the fixed 20×20 candidate pool; Random and Grid retain their defined candidate-generation policies. The comparison is between full strategy packages, not an isolated acquisition-function experiment.

The final directory [`results/final_30_paired_seed_v1/`](../results/final_30_paired_seed_v1/) records 720 completed trials and 28,800 attempts, with zero failed or under-budget trials. Grid’s trajectory is deterministic for each benchmark/budget; its rows across seeds are paired bookkeeping, not 30 independent Grid trajectories.

## Benchmarks and labels

- **Linear bands:** `z = x1 + 0.7*x2`; SAFE if `z < 0.70`, WARNING if `0.70 ≤ z < 1.15`, and FAILURE otherwise. Transition contours are clipped threshold lines.
- **Concentric regions:** `r² = (x1-0.5)² + (x2-0.5)²`; SAFE if `r² < 0.08`, WARNING if `0.08 ≤ r² < 0.16`, and FAILURE otherwise. Transitions are the two circles.
- `NOT_EVALUABLE` describes an inconclusive execution result, not another region. It consumes an execution attempt but is excluded from GPC training and its minimum-label gate.

The independent holdout is a post-search 31×31 grid generated from the reference implementation. Neither reference contours nor holdout labels are supplied to a search strategy or boundary estimator. The reference contour samplers use 101 points for the linear curves and 181 points for nonlinear circles unless another caller explicitly requests a resolution.

## Attempt accounting and incomplete outcomes

One unit is charged immediately before each execution attempt. A failed or non-completed execution consumes a unit; an exception terminates the trial; a returned non-completed status is recorded and the workflow continues. A completed `NOT_EVALUABLE` result also consumes a unit and is recorded. Invalid, duplicate, or locally rejected proposals do not execute and consume no unit. There are no automatic retries or replacement seeds.

For the final study, all trials consumed their full configured budget and all execution attempts completed. The runner nevertheless preserves counts and termination metadata so future studies can represent failures and missing outcomes without imputing them.

## Boundary scoring lanes

### Primary: common observation-only estimate

Every strategy’s observations are passed to `estimate_boundary`, estimator `observed-local-neighbor-midpoints-v2`. For each evaluable observation it inspects its three nearest labeled neighbors and retains a midpoint only for adjacent classes. It produces SAFE/WARNING and WARNING/FAILURE point sets without access to the oracle/reference implementation. The common estimate is scored against the independent reference using the symmetric nearest-point diagnostic.

### Secondary: native workflow estimate

The workflow-native estimate and score are preserved separately. Random/Grid use the observed-local-neighbor estimator. GPC may report `gpc-adjacent-class-probability-v1`, projecting the highest adjacent-class probability products from the candidate pool. The historical field `boundary_diagnostic_error` retains its native meaning in per-trial records; use `common_boundary_error` for the primary comparison.

The diagnostic is the mean of directed nearest-neighbor Euclidean distances from reference to estimate and estimate to reference, averaged across both transitions in normalized coordinates. It is resolution-, sparsity-, and point-density-sensitive; it is not physical distance and is not the approved RQ-02 metric. If a required estimated or reference transition is absent, the error is `null`; the transition discovery status and valid count remain explicit.

In the completed study, transition discovery was 30/30 in every cell except nonlinear Random at budget 20 (29/30). For seed 202821 that Random trial lacked SAFE/WARNING points, so common and native error were undefined. No missing value was replaced with zero.

## Holdout classification metrics

After each search, a common scikit-learn GPC classifier is fit to that trial’s eligible observations and evaluated on the independent holdout. It reports:

- Macro-F1: mean of class F1 scores.
- Balanced accuracy: mean of per-class recall.
- SAFE, WARNING, and FAILURE recall.
- Log loss with a `1e-15` floor for zero probabilities.
- Multiclass Brier score, averaged over holdout points and the fixed class vector.

These are secondary diagnostics of a fixed classifier trained on each strategy’s collected data. They do not replace boundary outcomes or define a winning strategy. Holdout metrics were available for all final trials.

## Statistical treatment

Outcomes are paired by seed within each benchmark and budget. The summaries report valid n, descriptive mean, sample standard deviation, median and IQR, plus per-seed adaptive-minus-baseline differences. Paired 95% t intervals are explicitly exploratory, unadjusted, and not confirmatory; no significance or superiority conclusion is warranted. OD-10 remains open for the approved inferential method and error definition.

Grid is deterministic at a fixed benchmark/budget. Its repeated rows are not independent replications and no Grid-arm standard error should be inferred from them. Paired differences versus Grid describe variability across the paired stochastic treatment seeds against one fixed Grid trajectory.

The machine-readable outputs are `final_trials.csv`, `final_summary.json`, each cell’s `summary.json`, and each trial’s metrics JSON. The manifest preserves the seed list, versions, Git revision/worktree state, project and source hashes, resolutions, and internal-study classification.

## Final-study findings

Mean primary common-boundary errors (lower is better):

| Benchmark / budget | Random | Grid | GPC uncertainty | GPC boundary |
|---|---:|---:|---:|---:|
| Linear / 20 | .163 | .071 | .120 | .101 |
| Linear / 40 | .121 | .057 | .081 | .041 |
| Linear / 60 | .108 | .044 | .059 | .021 |
| Nonlinear / 20 | .167 (n=29) | .091 | .157 | .185 |
| Nonlinear / 40 | .115 | .068 | .082 | .119 |
| Nonlinear / 60 | .090 | .047 | .075 | .070 |

Grid had the lowest mean primary error in all three nonlinear cells and at linear budget 20. GPC boundary had the lowest mean at linear budgets 40 and 60. GPC uncertainty’s mean error exceeded Grid’s in all six cells. These cell means do not establish an overall best strategy. The full paired distributions and exploratory intervals remain in `final_summary.json`.

## Earlier designs and superseded methods

- The initial Random/Grid demonstrations used smaller pilot budgets and seeds; they remain in historical result directories.
- The five-seed v4 reliability pilot used seeds 17, 23, 41, 53, 67 at budgets 20/40/60. It motivated the LHS warm-up but is preliminary.
- The prior expanded v4 comparison used 30 seeds derived from development seeds (17, 23, 41, 53, 67 plus 1009, 1020, …, 1273), generally at budget 20. It used native workflow estimator scores and is not the final common-estimator 720-trial design.
- The final study instead fixed fresh seeds 202801–202830, common observation-only primary scoring, and all three budgets. Its status remains internal development; formal protocol approvals remain pending.

Historical v3/v4 pilot JSON, earlier adaptive comparisons, and kernel/warm-up analyses remain under `results/`. The former per-pilot Markdown summaries were generated from pilot JSON and are not canonical records; their useful conclusions are summarized in [DEVELOPMENT_HISTORY.md](DEVELOPMENT_HISTORY.md).

## Limits and approval status

These benchmarks cannot model vehicle dynamics, simulator validity, real evaluator predicates, or production safety. The boundary score is illustrative; GPC convergence warnings and higher adaptive runtime are material limitations. The final run recorded 23,717 convergence warnings. The findings support internal synthetic feasibility, visualization, replay, and PoC preparation only. OD-01, OD-09, and OD-10 remain open; this study is not formal confirmatory research or production RQ-02 validation.

## Space-filling extension (separate study)

The follow-on extension is recorded separately in [`../results/space_filling_extension_v1/`](../results/space_filling_extension_v1/). It adds scrambled Sobol (`sobol-scrambled-prefix-v1`) and standalone scrambled LHS (`latin-hypercube-scrambled-qmc-v1`) for both unchanged benchmarks, budgets 20/40/60 and the same 30 seed identifiers. It completed **360 trials and 14,400 attempts** in **176.8 seconds**. The original 720-trial tree was not regenerated; the extension manifest records matching before/after fingerprints of that tree.

The combined exploratory analysis is generated by `python -m research.red_team_poc.visualization.src.space_filling_extension` and stored under `visualization/outputs/space_filling_extension/`. It validates study status, benchmark versions, budgets, seeds, holdout/pool resolutions, original-tree fingerprint, and all 1,080 unique trial identities. It reports cell means, medians, sample variability, valid/missing counts, discovery rates, holdout metrics, runtime components, supplementary spacing diagnostics and selected paired contrasts. Grid remains a deterministic trajectory repeated across seed rows. Contrasts are exploratory and unadjusted, and the six-strategy combined dataset is not confirmatory. The original findings above refer only to its original four arms and remain unchanged. OD-01, OD-09 and OD-10 remain open.

Fingerprint reconciliation: the earlier value `790ad470…` in the frozen protocol did not reproduce from the available repository state using its documented procedure. The run-time fingerprint is `d5f2de9b527922e8469eeb322c614fa2d9231e794e7b5b5727315b2fb77c81b6` (2,889 files / 170,684,022 bytes), matching before/after in both smoke and full-run manifests. All 2,889 original-study files are tracked and Git reports no changes under that path. The earlier per-file baseline or exact hash implementation is unavailable; this discrepancy alone does not establish that results were modified. See the reconciliation note in the extension protocol.
