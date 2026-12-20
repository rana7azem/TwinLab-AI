# TwinLab Red-Team Visualization Output Index

The completed studies and the adaptive pilot are synthetic, exploratory outputs. They are not confirmatory validation or vehicle-safety evidence.

## Completed studies

- [Original 720-trial study](../../results/final_30_paired_seed_v1/) — Random, Grid, GPC Uncertainty, and GPC Boundary; 30 paired seeds and budgets 20/40/60.
- [Space-filling extension](../../results/space_filling_extension_v1/) — adds scrambled Sobol and standalone Latin Hypercube; 360 additional trials.
- Scientific outputs are retained in PDF format only.

## Original-study figures

| Question | Location |
|---|---|
| Boundary error and boundary discovery | [02_boundary_discovery/](01_original_study/02_boundary_discovery/) |
| Holdout classification and reconstructed confusion matrices | [03_classification_performance/](01_original_study/03_classification_performance/) |
| Paired seed distributions and differences from Grid | [04_statistical_comparison/](01_original_study/04_statistical_comparison/) |
| Runtime and evaluation-efficiency comparisons | [05_computational_efficiency/](01_original_study/05_computational_efficiency/) |

Numerical results and reconstructed holdout cache remain in [outputs/](./). The findings report is in [01_original_study/reports/SCIENTIFIC_FINDINGS.md](01_original_study/reports/SCIENTIFIC_FINDINGS.md).

## Space-filling extension figures

| Question | Location |
|---|---|
| Candidate and coverage patterns | [01_sampling_and_coverage/](02_space_filling_extension/01_sampling_and_coverage/) |
| Boundary error and discovery | [02_boundary_discovery/](02_space_filling_extension/02_boundary_discovery/) |
| Holdout classification and confusion matrices | [03_classification_performance/](02_space_filling_extension/03_classification_performance/) |
| Paired differences | [04_statistical_comparison/](02_space_filling_extension/04_statistical_comparison/) |
| Runtime efficiency | [05_computational_efficiency/](02_space_filling_extension/05_computational_efficiency/) |

Numerical tables and the findings report are in [space_filling_extension/](space_filling_extension/) and [02_space_filling_extension/reports/](02_space_filling_extension/reports/).

## Adaptive extension

The controlled pilot is published in [03_adaptive_extension/pilot/](03_adaptive_extension/pilot/) with a boundary-error summary table and PDF figure. It contains five seeds (3101–3105), budgets 20/40/60, and the nine-strategy matched pilot inventory. The manifest is in [adaptive_extension_pilot_v1/](../../results/adaptive_extension_pilot_v1/manifest.json).

The completed adaptive extension contains 540 trials for RF Uncertainty, RF Boundary, and Hybrid Adaptive Boundary Refinement in [adaptive_extension_v1/](../../results/adaptive_extension_v1/). Combined nine-strategy summaries are in [04_combined_nine_strategy_analysis/data/](04_combined_nine_strategy_analysis/data/).

## Combined nine-strategy analysis

- Boundary-error PDF: [04_combined_nine_strategy_analysis/02_boundary_discovery/nine_strategy_boundary_error.pdf](04_combined_nine_strategy_analysis/02_boundary_discovery/nine_strategy_boundary_error.pdf)
- Complete numerical report: [nine_strategy_complete_report.csv](04_combined_nine_strategy_analysis/data/nine_strategy_complete_report.csv)
- Authoritative findings: [nine_strategy_findings.md](04_combined_nine_strategy_analysis/reports/nine_strategy_findings.md)

## Regeneration

From the repository root:

```powershell
& .\backend\.venv\Scripts\python.exe -m research.red_team_poc.visualization.src.generate_all
& .\backend\.venv\Scripts\python.exe -m research.red_team_poc.visualization.src.space_filling_extension
```

Scientific plotting exports vector PDF only. Interactive screenshots remain in [interactive/](interactive/) and are documentation assets, not scientific duplicates.

Launch the local explorer:

```powershell
& .\backend\.venv\Scripts\python.exe -m research.red_team_poc.visualization.src.interactive.server --port 8765
```
