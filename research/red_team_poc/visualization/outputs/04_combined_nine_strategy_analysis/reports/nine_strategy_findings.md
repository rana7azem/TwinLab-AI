# Nine-Strategy Synthetic Findings

## Scope

This combined analysis contains 1,620 retained main-study trials: 720 original, 360
space-filling, and 540 adaptive-extension trials. The five-seed adaptive pilot remains
separate and is not pooled with the main-study results.

The primary metric is the common observation-only boundary error. Lower is better.
Missing values remain unavailable rather than being converted to zero. Grid is
deterministic for a benchmark and budget, so repeated seed rows are not independent
Grid trajectories.

The complete 54-row report is
[nine_strategy_complete_report.csv](../data/nine_strategy_complete_report.csv), with
[nine_strategy_complete_report.json](../data/nine_strategy_complete_report.json) as
the machine-readable companion.

## Comparative interpretation

- Random Forest and GPC are compared only within matching benchmark, budget, and seed
  configurations.
- Entropy and boundary acquisitions are interpreted within their model family.
- Hybrid Adaptive Boundary Refinement is model-free and uses observed adjacent-class
  brackets rather than reference geometry or holdout labels.
- Adaptive versus non-adaptive findings are exploratory. No universal winner or
  confirmatory statistical superiority is claimed.
- Grid's repeated trajectories must not be interpreted as independent samples.

## Observed lowest mean common boundary error

| Benchmark | Budget | Lowest observed mean | Mean error | Discovery rate |
|---|---:|---|---:|---:|
| Linear | 20 | Grid | 0.070582 | 1.000 |
| Linear | 40 | GPC Boundary | 0.041226 | 1.000 |
| Linear | 60 | GPC Boundary | 0.021009 | 1.000 |
| Nonlinear | 20 | Grid | 0.091410 | 1.000 |
| Nonlinear | 40 | Grid | 0.067783 | 1.000 |
| Nonlinear | 60 | Grid | 0.046895 | 1.000 |

This is descriptive only. It does not establish universal superiority or a
confirmatory ranking.

## Missing measurements

Adaptive `run_study.py` artifacts do not record the existing runner's search/holdout
runtime components or GPC-style convergence warning counts. Those fields remain
unavailable for the adaptive extension. Historical native and secondary metrics are
reported only where recorded.

## Regeneration

```powershell
& .\backend\.venv\Scripts\python.exe .\research\red_team_poc\analyze_nine_strategy_report.py
& .\backend\.venv\Scripts\python.exe .\research\red_team_poc\analyze_nine_strategy.py
& .\backend\.venv\Scripts\python.exe -m research.red_team_poc.visualization.src.generate_all
& .\backend\.venv\Scripts\python.exe -m research.red_team_poc.visualization.src.space_filling_extension
```

## Limitations

The study covers only two deterministic two-dimensional synthetic benchmarks. Results
do not establish real vehicle safety, simulator validity, production readiness, or
RQ-02 validation. Formal research protocol approval remains pending. OD-01, OD-09,
and OD-10 remain open.
