# Space-Filling Extension — Preliminary Findings

**Status:** Internal synthetic development study — formal research protocol approval pending. OD-01, OD-09 and OD-10 remain open.

This report describes a synthetic internal development study only. The extension adds 360 trials / 14,400 attempts to the preserved 720-trial original. The combined 1,080-trial analysis is exploratory; intervals are unadjusted and do not establish superiority or production/real-world safety evidence.

Integrity note: the extension-run original-tree fingerprint matched before and after (2,889 files / 170,684,022 bytes, SHA-256 `d5f2de9b527922e8469eeb322c614fa2d9231e794e7b5b5727315b2fb77c81b6`). The earlier recorded `790ad470…` value could not be reproduced with its documented procedure; all original files are Git-tracked and the original path has no reported changes. Its earlier exact hash implementation/per-file baseline is unavailable, so this checksum discrepancy alone does not show altered artifacts. See the protocol reconciliation note.

## Mean common observation-only boundary error

Lower is better. Each cell uses the 30 paired seed identifiers where the metric is available; `n` is the valid count.

| Benchmark / budget | Random | Grid | Sobol | LHS | GPC uncertainty | GPC boundary | Lowest mean |
|---|---:|---:|---:|---:|---:|---:|---|
| Linear / 20 | 0.163 (n=30) | 0.071 (n=30) | 0.112 (n=30) | 0.123 (n=29) | 0.120 (n=30) | 0.101 (n=30) | Grid |
| Linear / 40 | 0.121 (n=30) | 0.057 (n=30) | 0.081 (n=30) | 0.097 (n=30) | 0.081 (n=30) | 0.041 (n=30) | GPC boundary |
| Linear / 60 | 0.108 (n=30) | 0.044 (n=30) | 0.070 (n=30) | 0.088 (n=30) | 0.059 (n=30) | 0.021 (n=30) | GPC boundary |
| Nonlinear / 20 | 0.167 (n=29) | 0.091 (n=30) | 0.153 (n=30) | 0.141 (n=30) | 0.157 (n=30) | 0.185 (n=30) | Grid |
| Nonlinear / 40 | 0.115 (n=30) | 0.068 (n=30) | 0.081 (n=30) | 0.100 (n=30) | 0.082 (n=30) | 0.119 (n=30) | Grid |
| Nonlinear / 60 | 0.090 (n=30) | 0.047 (n=30) | 0.062 (n=30) | 0.079 (n=30) | 0.075 (n=30) | 0.070 (n=30) | Grid |

## Interpretation

- The lowest cell mean is descriptive and does not imply a statistically established winner.
- Discovery, classification, runtime components and spacing diagnostics are summarized in `six_strategy_summary.csv`; seed-paired differences and unadjusted 95% t intervals are in `paired_contrasts.csv`.
- Grid is deterministic at a fixed benchmark and budget. Its repeated seed rows are not independent Grid trajectories.
- Search/workflow time and common post-trial holdout scoring time are plotted separately. The holdout classifier is shared post-trial scoring and is not part of Sobol/LHS candidate selection.
- Reconstructed holdout confusion matrices are checked against recorded holdout scores; the budget-40 six-strategy figure is illustrative and exact counts for every benchmark/budget/strategy are in `holdout_confusions.csv`.
- Sobol and LHS are compared as complete non-adaptive search packages. Matching seed numbers do not mean they sampled matching coordinates.
- Two synthetic benchmarks do not establish behavior on arbitrary parameter spaces or real driving scenarios.

## Figures

Each figure is exported as a vector PDF: `candidate_distributions`, `common_boundary_error`, `boundary_discovery`, `classification_performance`, `holdout_confusion_matrices_budget40`, `computational_efficiency`, `space_filling_diagnostics`, and `paired_differences`. Confusion matrix counts for all budgets are in `holdout_confusions.csv` and its JSON companion.
