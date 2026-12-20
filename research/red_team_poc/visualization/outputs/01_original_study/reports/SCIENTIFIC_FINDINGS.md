# Scientific Findings — Stage 1 Visualization

**Study status:** Internal synthetic development study — formal research protocol approval pending. OD-01, OD-09, and OD-10 remain open. These findings are exploratory synthetic evidence, not confirmatory RQ-02 validation, production safety evidence, or real-world vehicle-safety evidence.

The visualization figures are generated from `results/final_30_paired_seed_v1/`. They preserve the study’s paired seeds, common/native score separation, unavailable metrics, deterministic Grid interpretation, and exploratory-only intervals.

## Boundary estimation

The primary common observation-only mean errors are:

| Benchmark / budget | Random | Grid | GPC uncertainty | GPC boundary |
|---|---:|---:|---:|---:|
| Linear / 20 | .163 | .071 | .120 | .101 |
| Linear / 40 | .121 | .057 | .081 | .041 |
| Linear / 60 | .108 | .044 | .059 | .021 |
| Nonlinear / 20 | .167 (n=29) | .091 | .157 | .185 |
| Nonlinear / 40 | .115 | .068 | .082 | .119 |
| Nonlinear / 60 | .090 | .047 | .075 | .070 |

Grid has the lowest mean in all three nonlinear cells and linear budget 20. GPC boundary has the lowest mean at linear budgets 40 and 60. GPC uncertainty’s mean error is above Grid’s in all six cells. The native GPC score produces a different ranking in some cells and is shown separately; it must not be substituted for the common score.

Boundary results vary by geometry and budget. GPC boundary performs strongly on the linear bands at larger budgets, while its nonlinear means exceed Grid in all three cells. The GPC strategies’ uncertainty and boundary acquisition rules therefore do not yield a universal advantage in this study.

## Boundary discovery and unavailable outcomes

Both common transitions were discovered in **719 of 720** trials. The sole missing case is nonlinear Random Search, budget 20, seed **202821**, which did not produce a SAFE/WARNING transition. Its common and native boundary error remain undefined; the visualization leaves them unavailable rather than imputing zero. All other trial cells have 30/30 two-transition discovery.

Discovery and error answer different questions: finding both transitions does not imply a precise estimate. The symmetric nearest-point score depends on point density and resolution and remains a synthetic diagnostic, not the approved RQ-02 measure.

## Classification trade-offs

At budget 60, linear Grid and GPC boundary both classify the reference holdout well; GPC boundary’s mean Macro-F1 and balanced accuracy are .995 and .995. On nonlinear data, GPC boundary has mean Macro-F1 .891 and balanced accuracy .898, with SAFE/WARNING/FAILURE recall .943/.793/.957.

The nonlinear classification results expose different failure modes. Grid reaches SAFE and FAILURE recall of 1.000 but WARNING recall is .089 (Macro-F1 .630). GPC uncertainty reaches WARNING recall .980 but SAFE recall is .329 (Macro-F1 .671). These are secondary diagnostics from a fixed synthetic classifier and do not overturn the primary boundary-error result or determine a best search method.

Per-point holdout predictions were not stored in the original artifacts. Confusion matrices in the visualization package are reconstructed from each recorded trial’s observations with the frozen 31×31 reference holdout, GPC configuration, seed, and software/source versions. The replay checks its Macro-F1, balanced accuracy, per-class recall, log loss, and Brier score against the saved trial metrics before including counts. The plotted matrices are explicitly marked reconstructed.

## Computational cost and convergence warnings

At budget 60, mean recorded runtime for GPC strategies is approximately **7.2–8.0 seconds per trial**, compared with **0.23–0.27 seconds** for Random/Grid in these synthetic runs. Runtime includes adaptive workflow fits where applicable, boundary scoring, and final holdout scoring. This is material selector/scoring overhead relative to the inexpensive synthetic evaluator; it should not be generalized to production simulator workloads.

The study recorded **23,717 GPC convergence warnings**: 22,061 during workflow fits and 1,656 during final holdout scoring. By strategy records, 12,153 are associated with GPC uncertainty trials, 10,793 with GPC boundary trials, and 771 with Random/Grid holdout-scoring classifiers. The warning indicates an optimized hyperparameter approached a configured bound; it does not by itself invalidate a trial. No trial failed because of these warnings.

## Statistical interpretation and Grid

The figures show per-seed paired differences against Grid and unadjusted exploratory 95% paired t intervals. They are descriptive, are not multiplicity-adjusted, and do not establish statistical superiority. Grid is deterministic for each benchmark/budget; its 30 seed-indexed rows describe one fixed search trajectory, not 30 independent Grid searches. Paired contrasts describe stochastic strategy differences against that fixed trajectory.

## Limitations and unexpected findings

- Grid is a strong low-cost baseline in this particular synthetic geometry, but its nonlinear holdout classifier largely misses the WARNING region at budget 60.
- GPC uncertainty improves WARNING recall on the nonlinear holdout but has much lower SAFE recall. Boundary-focused GPC performs more evenly, yet its nonlinear boundary error is higher than Grid in each cell.
- One Random/nonlinear/budget-20 trial lacks a boundary transition; dropping or replacing it would hide a meaningful discovery failure.
- GPC runtime and warning volume are high relative to the synthetic evaluator. A warning count is diagnostic, not a validity verdict.
- The benchmarks use normalized mathematical regions, not vehicle dynamics, CARLA, the TwinLab Simulation Hub, baseline Driving Agent, or Evaluation Engine.
- The study’s boundary score, holdout metrics, and exploratory intervals do not close OD-01, OD-09, or OD-10 and do not establish production RQ-02 or vehicle safety.

## Generated figures

Vector PDF scientific figures are written under the organized `visualization/outputs/` structure:

1. `boundary_error_common`
2. `boundary_error_native`
3. `boundary_discovery`
4. `classification_performance`
5. `classification_confusion_matrices_reconstructed`
6. `paired_seed_distributions`
7. `paired_differences_vs_grid`
8. `computational_efficiency`
9. `evaluation_efficiency`

See [`README.md`](../README.md) for generation and interpretation instructions. The generator also writes `figure_manifest.json` and a verified `reconstructed_holdout_confusions.json` cache.
