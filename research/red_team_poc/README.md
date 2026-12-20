# TwinLab AI Red-Team Synthetic PoC

This is the entry point for the Red-Team research PoC. It summarizes the implementation, verified commands, completed synthetic study, and next steps. Detailed information is in [experimental methodology](docs/EXPERIMENTAL_METHODOLOGY.md), [technical reference](docs/TECHNICAL_REFERENCE.md), and [development history](docs/DEVELOPMENT_HISTORY.md).

All oracle labels, trial outputs, metrics, and plots are **synthetic**. This PoC is separate from the Engineering Agent. It is not production Red-Team behavior, simulator evidence, or validation of RQ-02. OD-01, OD-09, and OD-10 remain open.

## What is implemented

The backend implements the nine-strategy final synthetic portfolio: Random Search,
deterministic Grid Search, scrambled Sobol Search, standalone Latin Hypercube Search,
GPC uncertainty and boundary sampling, Random Forest uncertainty and boundary sampling,
and Hybrid Adaptive Boundary Refinement. The strategies share candidate validation,
sequential synthetic execution, workflow history, boundary estimators, and JSON/CSV/SVG
reporting. Detailed source map and behavior are in [TECHNICAL_REFERENCE.md](docs/TECHNICAL_REFERENCE.md).

The two versioned test domains are linear and concentric nonlinear three-class regions over normalized `x1,x2 ∈ [0,1]`. GPC requires all three eligible classes, at least 12 SAFE/WARNING/FAILURE labels, and at least two of each before acquisition. Its fixed seeded LHS warm-up and maximin fallback consume the same execution budget.

## Repository layout

```text
backend/app/modules/agents/
├── engineering_agent/                 # Separate Engineering Agent
└── red_team/                           # Backend PoC package
    ├── algorithms/                     # Strategies, sampling, GPC/acquisition
    ├── application/                    # Workflow, estimators, reporting
    ├── domain/                         # Candidate, observation, session values
    ├── infrastructure/synthetic/       # Oracle and independent reference
    └── tests/                           # Red-Team backend tests

research/red_team_poc/
├── README.md                           # Project entry point
├── docs/                               # Three detailed supporting documents
├── run_study.py                        # Single, comparative, and interactive runs
├── run_adaptive_comparison.py          # Paired pilots and protected final runner
├── holdout.py                          # Independent post-search holdout scoring
├── analyze_cold_starts.py              # Historical warm-up analysis
├── run_kernel_ablation.py              # Archived-prefix kernel analysis
├── summarize_reliability_pilot.py      # v4 pilot summary generator
├── visualization/                      # Scientific figures and local interactive explorer
└── results/                            # Historical and final experimental evidence

docs/architecture/red-team/             # Requirements, governance, and design records
```

The final study is at [`results/final_30_paired_seed_v1/`](results/final_30_paired_seed_v1/). It includes six benchmark/budget cells (`linear` and `nonlinear`, each at budgets 20, 40, and 60). The runner, backend module, and architecture documents remain in their existing locations.

The separate scrambled Sobol and standalone Latin Hypercube extension is at [`results/space_filling_extension_v1/`](results/space_filling_extension_v1/); it adds 360 trials and 14,400 attempts without changing the original 720-trial tree. Combined six-strategy exploratory summaries and figures are in [`visualization/outputs/space_filling_extension/`](visualization/outputs/space_filling_extension/). The extension protocol, versions, sampling rules and original-study fingerprint are recorded in [SPACE_FILLING_EXTENSION_PROTOCOL.md](docs/SPACE_FILLING_EXTENSION_PROTOCOL.md).

Stage 1 scientific figures, reconstructed holdout confusion matrices, and the Stage 2 interactive explorer are documented in the [visualization guide](visualization/README.md#start-the-interactive-explorer). The guide includes launch instructions, control descriptions, benchmark and algorithm comparison modes, and tips for interpreting maps and metrics. Both stages read the completed study and keep generated outputs outside the immutable final-study tree.

## Setup

The backend requires Python `>=3.12,<3.13`. From the repository root in PowerShell:

```powershell
py -3.12 -m venv .\backend\.venv
& .\backend\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\backend\.venv\Scripts\python.exe -m pip install -e ".\backend[test,red-team-ml]"
& .\backend\.venv\Scripts\python.exe --version
& .\backend\.venv\Scripts\python.exe -c "import app.modules.agents.red_team; import sklearn; print(sklearn.__version__)"
```

`test` installs pytest/Ruff and related test tools. `red-team-ml` installs scikit-learn, required for GPC and research holdout scoring. Core backend dependencies are declared in [`backend/pyproject.toml`](../../backend/pyproject.toml). No backend lockfile is present; the final manifest records the Python, NumPy, SciPy, and scikit-learn versions and source hashes used by the completed study.

## Run algorithms

The verified `run_study.py` CLI accepts `benchmark` or `interactive` mode. These examples run each strategy for 20 attempts, linear benchmark, seed 17, writing to a currently unused directory:

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
$output = '.\research\red_team_poc\results\manual_runs'

& $python .\research\red_team_poc\run_study.py benchmark --strategies random --benchmark linear --budget 20 --seeds 17 --output $output
& $python .\research\red_team_poc\run_study.py benchmark --strategies grid --benchmark linear --budget 20 --seeds 17 --output $output
& $python .\research\red_team_poc\run_study.py benchmark --strategies sobol --benchmark linear --budget 20 --seeds 17 --output $output
& $python .\research\red_team_poc\run_study.py benchmark --strategies latin_hypercube --benchmark linear --budget 20 --seeds 17 --output $output
& $python .\research\red_team_poc\run_study.py benchmark --strategies gpc_uncertainty --benchmark linear --budget 20 --seeds 17 --output $output
& $python .\research\red_team_poc\run_study.py benchmark --strategies gpc_boundary --benchmark linear --budget 20 --seeds 17 --output $output
```

Other options include `--benchmark nonlinear`, comma-separated `--strategies` and `--seeds`, `--budget`, `--noise-probability`, candidate-pool and holdout resolutions, coordinate bounds, and grid resolution. Benchmark outputs are nested under `<output>/benchmarks/<benchmark>/`. For interactive local approval:

```powershell
& $python .\research\red_team_poc\run_study.py interactive --strategy gpc_boundary --benchmark nonlinear --budget 16 --seed 17 --output $output
```

Enter `y` to approve, `n` or Enter to reject, or `q` to cancel. This is a local PoC control, not production authentication. Inspect the live options with `run_study.py --help` and `run_adaptive_comparison.py --help`.

For a four-strategy paired pilot, use an unused output root:

```powershell
& $python .\research\red_team_poc\run_adaptive_comparison.py --benchmark linear --study pilot_corrected --budget 20 --output-root '.\research\red_team_poc\results\manual_comparisons'
```

Historical comparison modes can overwrite files if their output root is reused. The completed final-study directory is protected and already exists; do not rerun its command. See [EXPERIMENTAL_METHODOLOGY.md](docs/EXPERIMENTAL_METHODOLOGY.md) for its fixed configuration and approval status.

## Test and verify

From the repository root:

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
& $python -m pytest -p no:cacheprovider .\backend\app\modules\agents\red_team\tests
& $python -m pytest -p no:cacheprovider .\backend
& $python -m ruff check .\backend
& $python -m compileall -q .\backend\app .\research\red_team_poc
git diff --check
```

## Completed final study

The internal study comprised four strategies × two benchmarks × three budgets × 30 paired seeds (202801–202830): **720 trials**, **28,800 attempts**, and **2,889 files / 162.78 MiB**. The manifest records the status **“Internal synthetic development study — formal research protocol approval pending.”** The observed manifest window was **26m 55s**; 23,717 GPC convergence warnings were recorded. OD-01, OD-09, and OD-10 remain open.

The common observation-only boundary estimator found lower mean error for Grid in all nonlinear cells and linear budget 20; GPC boundary had the lowest mean at linear budgets 40 and 60. GPC uncertainty’s mean error was higher than Grid in every cell. Two-transition discovery was 30/30 except nonlinear Random at budget 20 (29/30). These are exploratory synthetic results, not a confirmatory ranking. Full findings and paths are in [EXPERIMENTAL_METHODOLOGY.md](docs/EXPERIMENTAL_METHODOLOGY.md).

## Space-filling extension

The extension executed 360 trials / 14,400 evaluation attempts across Sobol and standalone LHS, two synthetic benchmarks, budgets 20/40/60 and the same 30 seed identifiers. It completed in 176.8 seconds. Its separate analysis generates six-strategy PNG/PDF figures and a per-cell summary CSV. Run the analysis with `& $python -m research.red_team_poc.visualization.src.space_filling_extension`; it validates both datasets and refuses incompatible or incomplete inputs. The extension directory and analysis outputs already exist; the protected runner refuses to overwrite them. Results are exploratory only; OD-01, OD-09 and OD-10 remain open.

Each trial cell contains workflow JSON, candidate CSV, SVG, and metrics JSON. The study root contains `manifest.json`, six cell summaries, `final_trials.csv`, and `final_summary.json`. Workflow/configuration and replay details are in [TECHNICAL_REFERENCE.md](docs/TECHNICAL_REFERENCE.md).

## Reproduction cautions and next stages

Use unique output directories when replaying individual trials or historical comparisons. `analyze_cold_starts.py` writes `results/cold_start_comparison_v1.json`; `run_kernel_ablation.py` writes `results/gpc_kernel_ablations_v2.json`; both destinations already exist. `summarize_reliability_pilot.py` rewrites the v4 pilot’s `pilot_summary.json` and generates a Markdown summary; do not run it over historical outputs casually. The final runner does not resume or overwrite the completed study.

Stage 1 scientific figures and findings, plus the implemented Stage 2 local interactive strategy/benchmark/trial explorer, are in [visualization/](visualization/README.md). The explorer replays saved candidate trajectories, verifies deterministic proposals, and reconstructs GPC maps only when the recorded source versions and observation gate permit it. Further predeclared algorithm evaluation and platform/simulator integrations remain future work after approved interfaces and research decisions. Do not treat synthetic results as production safety evidence.
