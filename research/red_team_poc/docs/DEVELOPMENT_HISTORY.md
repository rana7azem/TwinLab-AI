# Red-Team Development History

This chronology preserves the decisions and findings from superseded reports. It is descriptive: earlier results are not interchangeable with the completed study in [EXPERIMENTAL_METHODOLOGY.md](EXPERIMENTAL_METHODOLOGY.md). The independent governance and target-design records under [`docs/architecture/red-team/`](../../../docs/architecture/red-team/) remain the authoritative source for requirements and open decisions.

## Initial synthetic feasibility runs

The first technical report compared Random Search and Grid Search on small linear and nonlinear benchmark runs. At budget 64 with seeds 17, 23, and 41, observed mean boundary errors were 0.06159 for Random and 0.06724 for Grid. In a separate budget-16 run, linear means were 0.14578 for Random and 0.09401 for Grid; nonlinear Random error averaged 0.19370 while Grid did not discover a reportable boundary in any of the three runs. These small runs were exploratory and exposed the sensitivity of boundary metrics to budget and transition discovery.

## Early adaptive comparison and GPC limitation

The first adaptive comparison used a five-seed, 40-trial budget-20 pilot. On the linear benchmark, common boundary errors were 0.2126 (Random), 0.0706 (Grid), 0.1175 (GPC uncertainty), and 0.0664 (GPC boundary). On the nonlinear benchmark, corresponding means were 0.1635 for Random (four available estimates), 0.0914 for Grid, 0.3653 for GPC uncertainty, and 0.3438 for GPC boundary.

An expanded, earlier 30-seed budget-20 comparison comprised 240 trials and used native estimator scoring. Its seed set and scoring configuration differ from the final study. It reported linear means of 0.1792, 0.0706, 0.1175, and 0.0664 for Random, Grid, GPC uncertainty, and GPC boundary; nonlinear means were 0.1934 (27 available), 0.0914, 0.3653, and 0.3438. In nonlinear GPC runs, sparse early samples could cause the classifier to collapse to a single predicted class. One recorded warm-up had training counts SAFE 1, WARNING 1, FAILURE 18; the holdout classifier predicted all points as FAILURE. The pilot also recorded high aggregate GPC convergence warnings. These findings motivated a stricter and reproducible warm-up gate; they are not final-study evidence.

## Warm-up reliability work

The v3 adaptive gate could permit acquisition with too few observations. A seed-17 nonlinear trace reached the gate with counts 1/1/8; at sequence 11 its recorded entropy was 1.0706 and boundary acquisition score was 0.20467. RBF length scales could also reach their configured upper bound of 2.0. A v3 reliability pilot was invalid for comparing warm-up sequences because it rebuilt the Latin-hypercube sequence from a shrinking candidate pool.

Version 4 fixed the candidate pool for the seeded 12-point stratified Latin-hypercube warm-up. In five-seed warm-up analyses, LHS reached the acquisition gate in all five seeds, with average first-12 class counts of 2.4 SAFE, 3.4 WARNING, and 6.2 FAILURE on the nonlinear benchmark. Maximin and coarse-grid warm-ups reached the gate in none; the tested hybrid reached it in three of five. Version 4.1 further excluded `NOT_EVALUABLE` outcomes from the gate and GPC training. The resulting eligibility rule requires 12 evaluable observations, all three classes, and at least two examples per class. Until eligible, maximin coverage provides the fallback proposals.

Kernel ablations over archived prefixes of 10, 12, and 20 observations tried RBF, tighter Matern, and one-restart variants. They did not establish a reason to replace the configured kernel. A separate five-seed v4 pilot at nonlinear budget 60 reported zero mean SAFE recall for GPC uncertainty and 0.9179 Macro F1 for boundary GPC; these small descriptive pilot results are retained as historical context only.

## Protocol and implementation corrections

The implementation review captured an earlier code snapshot and identified issues in the adaptive contract, budget typing, failure accounting, and estimator behavior. Those findings led to corrections before the final run. The frozen final configuration, including common and native scoring lanes, exclusions, attempt accounting, seeds, budgets, benchmarks, and exploratory analysis plan, is fully specified in [EXPERIMENTAL_METHODOLOGY.md](EXPERIMENTAL_METHODOLOGY.md). The detailed implemented contracts are in [TECHNICAL_REFERENCE.md](TECHNICAL_REFERENCE.md).

## Completed internal development study

The final paired study used four strategies, two synthetic benchmarks, budgets 20, 40, and 60, and seeds 202801–202830: 720 trials in six cells. It preserved both the common observation-only boundary score and each strategy’s native estimate score. The final manifest identifies the work as **“Internal synthetic development study — formal research protocol approval pending.”** OD-01, OD-09, and OD-10 remain open. The final results supersede earlier comparisons for current exploratory summaries, but do not close governance decisions or establish confirmatory, production RQ-02, or real-world vehicle safety evidence.

The original result tree and historical pilots remain preserved. The later strategy extension and its separate results are documented below; they do not revise the original chronology or its four-arm findings. Use the README for commands, the methodology document for study designs and findings, and the technical reference for source and data behavior.

## Space-filling strategy extension

The follow-on internal synthetic extension implemented seeded scrambled Sobol and standalone scrambled Latin Hypercube strategies, with frozen versions and sampling details in [SPACE_FILLING_EXTENSION_PROTOCOL.md](SPACE_FILLING_EXTENSION_PROTOCOL.md). It ran 360 trials / 14,400 attempts across both existing benchmarks, all three budgets, and seeds 202801–202830, completing in 176.8 seconds. The original 720-trial directory remains an independent immutable input. Combined six-strategy comparisons and visualizations are generated into `visualization/outputs/space_filling_extension/`; their metrics and figure descriptions are in the generated findings report. They are exploratory only; formal protocol approval remains pending and OD-01, OD-09, OD-10 remain open.
