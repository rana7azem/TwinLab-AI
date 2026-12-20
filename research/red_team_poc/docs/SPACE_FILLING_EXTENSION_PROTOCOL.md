# Space-Filling Strategy Extension Protocol

## Status and separation

This is a new internal synthetic development extension. The original `final_30_paired_seed_v1` dataset remains immutable and contains only its original four strategies. Extension artifacts are stored separately in `results/space_filling_extension_v1/`. The classification remains **Internal synthetic development study — formal research protocol approval pending.** OD-01, OD-09, and OD-10 remain open. All comparisons are exploratory and are not production RQ-02 validation or real-world safety evidence.

## Frozen strategy versions

| Identifier | Version | Sampling implementation |
|---|---|---|
| `sobol` | `sobol-scrambled-prefix-v1` | SciPy `qmc.Sobol(d=2, scramble=True, rng=numpy.random.default_rng(seed))`; generate the smallest complete power-of-two design covering the budget, then evaluate the requested prefix. |
| `latin_hypercube` | `latin-hypercube-scrambled-qmc-v1` | SciPy `qmc.LatinHypercube(d=2, scramble=True, rng=numpy.random.default_rng(seed))`; generate one standard randomized design of exactly the requested budget, with no optimization. |

The implementation uses the installed SciPy 1.18.1 QMC `rng` API. Both methods scale unit-square points into the configured parameter bounds, generate their full design once, and consume points in saved order. Candidate selection is independent of evaluator labels. Workflow validation and duplicate handling remain authoritative.

For Sobol budgets 20, 40, and 60, the generated design sizes are 32, 64, and 64 respectively; only the first 20, 40, or 60 points are evaluated. A truncated prefix does not retain every balance guarantee of the complete power-of-two design. LHS designs are generated for their exact budget; different budget designs are independently randomized and are not promised to be nested.

## Frozen extension design

- Strategies: `sobol`, `latin_hypercube`.
- Benchmarks and versions: Linear `synthetic-2d-v1`; Nonlinear `synthetic-nonlinear-2d-v1`.
- Budgets: 20, 40, and 60 evaluation attempts.
- Paired seeds: 202801 through 202830 inclusive.
- Planned extension: 360 unique trials and 14,400 planned evaluation attempts.
- Common post-trial holdout classifier and scoring, common/native boundary estimators, reference geometry, unavailable-metric handling, and synthetic oracle versions are reused from the original runner.
- These are comparisons of complete search-strategy packages. Matching seed numbers do not imply matching candidate points across strategies. Standalone LHS is not a causal isolation of the GPC warm-up effect.

Before this protocol was frozen, the original study directory was fingerprinted as **2,889 files / 170,684,022 bytes** with the aggregate SHA-256 below:

`790ad4703d9dfa8d96af780a5aaac071f582b18334e35e1325580a1a2b791bde`

Fingerprint calculation: recursively enumerate regular files under the study root; sort by relative POSIX path; for each file append UTF-8 bytes of `relative_path + NUL + lowercase_hex_SHA256(file_bytes) + NUL + decimal_file_size + LF`; SHA-256 the concatenated byte stream. Recompute the same formula after implementation and after the extension run. This value uses the path/content/size procedure; values from a different aggregation formula are not directly comparable.

## Smoke study and final execution

The smoke configuration uses development seeds 17 and 23, both benchmarks, both new strategies, and budget 8. It is saved under `results/space_filling_smoke_v1/` and is not part of the predeclared comparison.

The full extension uses only the frozen seeds and budgets above and is written incrementally to `.space_filling_extension_v1.inprogress/`. Existing staging or final output causes the runner to refuse to start; it never overwrites either. A failed run retains its partial staging artifacts and an incomplete manifest. Publication to `space_filling_extension_v1/` occurs only after all 360 trial identities, expected artifacts, budget counts, and summaries validate.

Any combined analysis loads the original and extension as separate validated inputs. It does not merge, rewrite, or regenerate original raw artifacts. Compatibility must be checked before pooled comparisons. Statistical intervals and strategy comparisons remain exploratory and unadjusted.

## Post-execution fingerprint reconciliation

The earlier pre-implementation value recorded above (`790ad470…`) could not be reproduced from the available repository state. Recomputing the documented path/content/size procedure at extension execution produced **2,889 files / 170,684,022 bytes / `d5f2de9b527922e8469eeb322c614fa2d9231e794e7b5b5727315b2fb77c81b6`**. The smoke and full-run manifests record this same value before and after their respective runs. Git reports all 2,889 original-study files tracked and no modified or untracked files under that directory. The earlier procedure's exact implementation or per-file baseline was not retained, so its checksum discrepancy cannot be reconciled further from available evidence. This mismatch alone is not evidence of changed results; integrity is confirmed from the recorded execution baseline onward, with repository tracking providing an additional check.
