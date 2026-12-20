# Red-Team Scientific Visualization · Stages 1 and 2

The interactive explorer uses an algorithm-first workflow. Choose an algorithm,
then a logical or physical study source, benchmark, budget, and seed. The
`Combined Main Study — 1,620 trials` view resolves each algorithm to its existing
physical dataset without copying or rewriting artifacts. The adaptive pilot remains
available as a separate five-seed source.

This offline Python package validates and visualizes two separate synthetic datasets: the original 720-trial study in [`../results/final_30_paired_seed_v1/`](../results/final_30_paired_seed_v1/) and the 360-trial Sobol/LHS extension in [`../results/space_filling_extension_v1/`](../results/space_filling_extension_v1/). The combined six-strategy analysis is exploratory and does not rewrite either dataset. Stage 1 keeps the original four-strategy figures and exports the extension comparison to `outputs/space_filling_extension/`; Stage 2 loads one selected recorded trial at a time from either dataset. Neither stage runs a new search or connects to the production frontend. Both studies remain classified **“Internal synthetic development study — formal research protocol approval pending.”** OD-01, OD-09, and OD-10 remain open.

## Start the interactive explorer

The explorer lets you look through experiments that are already in the study. It does **not** run a new experiment. Keep the server running while you use the page.

1. Open PowerShell at the repository root (`twinlab-AI`).
2. Start the local server:

   ```powershell
   & .\backend\.venv\Scripts\python.exe -m research.red_team_poc.visualization.src.interactive.server --port 8765
   ```

3. Open [http://127.0.0.1:8765/](http://127.0.0.1:8765/) in your browser.
4. When finished, return to the PowerShell window and press **Ctrl+C**.

If port 8765 is already in use, change the command to `--port 8766` and open `http://127.0.0.1:8766/`. If the virtual environment or required packages are missing, follow the setup instructions under [Install and run](#install-and-run).

## Choose an experiment

Use the first four selectors to choose one completed study trial:

| Option | What it selects |
|---|---|
| **Dataset** | Original 720-trial study or the separate 360-trial space-filling extension. |
| **Algorithm** | Random, Grid, Sobol, Standalone Latin Hypercube, GPC Uncertainty, or GPC Boundary-focused Search (only strategies present in the selected dataset are offered). |
| **Benchmark** | Linear or Nonlinear synthetic test problem. |
| **Evaluation budget** | 20, 40, or 60 candidate evaluations. |
| **Study seed** | One of the paired study seeds, 202801-202830. |

Only combinations in the completed datasets are offered. Changing a selector loads that saved trial; it does not start another search. The selected dataset and its provenance are shown in the experiment details.

## Compare two trials

Check **Compare a second trial**, then choose **Compare by**:

| Compare by | What stays the same | What changes |
|---|---|---|
| **Algorithm (same benchmark)** | Benchmark, budget, and seed. | Comparison dataset and algorithm; this supports cross-dataset strategy pairs. |
| **Benchmark (Linear vs Nonlinear)** | Algorithm, budget, and seed. | Benchmark; choose Linear or Nonlinear in the next selector. |

The two parameter-space plots appear side by side, with the second trial's metrics below the primary trial's metrics. For Random Search and the GPC strategies, the matching seed gives a paired comparison. Grid is deterministic for a given benchmark and budget, so its repeated seed rows are not independent Grid runs.

Sobol and LHS use fixed, label-independent sequences. Sobol's generated but unused tail points are not displayed as evaluated observations; its metadata records requested budget and generated sequence size. LHS replays the saved order and metadata; neither non-adaptive method has GPC probability, entropy or acquisition layers. The post-trial holdout metrics remain separate from search behavior.

## Generate six-strategy figures and summaries

From the repository root, run the validated combined analysis:

```powershell
& .\backend\.venv\Scripts\python.exe -m research.red_team_poc.visualization.src.space_filling_extension
```

Outputs are organized under `visualization/outputs/` by study and scientific purpose. The extension numerical tables remain under `visualization/outputs/space_filling_extension/`; scientific figures are vector PDFs. Confusion matrices are reconstructed from frozen holdout inputs and verified against saved metrics; this does not rerun search trials. This is a read-only analysis of the original and extension records. It validates compatibility and trial identities before pooling. The original Stage 1 figures continue to describe the original four-strategy study only.

## Replay and inspect candidates

- **Restart** returns to the start of the saved sequence. **Step back** and **Step forward** move one recorded candidate. **Play/Pause** advances automatically; **Playback speed** changes its pace.
- Drag the iteration slider to jump to a step. The readout shows completed candidates and the current workflow phase. Candidate locations and order come from the saved trial; the explorer does not invent intermediate points.
- Select a visible point or use **Evaluated candidate** to see its sequence number, coordinates, observed class, execution/validation status, workflow phase, rationale, score (when recorded), and related workflow events.
- A candidate's observed result appears only after playback reaches that candidate. Earlier steps do not reveal future observations.

## Read the parameter-space map

The axes are normalized `x1` and `x2`, each from 0 to 1. The legend and source labels distinguish:

- **Reference regions / reference boundary:** the synthetic benchmark's known geometry, shown for context. This is reference information, not an observation made by the search.
- **Filled circles and numbers:** recorded candidate observations and their sequence numbers. Colors identify SAFE, WARNING, and FAILURE.
- **Final common estimate:** the observation-only boundary estimate used for the primary boundary comparison.
- **Final native estimate:** the estimate produced by the workflow's native boundary method. Keep this separate from the common estimate.
- **Current reconstructed contour:** an intermediate GPC model contour at the selected playback step. It is a visualization, not a saved final study metric.
- **Next candidate outline:** the next recorded candidate in the sequence.

Use the checkboxes to show or hide each boundary source. For GPC strategies, **Model map** offers:

| Layer | How to read it |
|---|---|
| `P(SAFE)`, `P(WARNING)`, `P(FAILURE)` | The reconstructed model's probability estimate for that class at each location. |
| **Predicted class** | The class with the highest reconstructed probability. |
| **Predictive entropy** | The model's uncertainty across its three class probabilities; higher entropy means less certainty. |
| **Acquisition score** | The selected GPC strategy's search priority: predictive entropy for uncertainty sampling, or adjacent-class probability for boundary-focused sampling. |

These maps appear only after the saved candidate sequence passes exact replay and the observations visible at the selected step pass the original GPC reliability gate: at least 12 eligible observations, all three classes present, and at least two observations per class. The model uses observations up to that step only. Reference and holdout labels do not train the model or guide candidate selection. If the checks fail, the map is marked unavailable; the saved candidate playback remains available.

## Understand the recorded-results panel

The primary panel reports values saved for the selected trial. The comparison panel reports the other trial's values.

| Result | Meaning |
|---|---|
| **Actual attempts** | Total attempts recorded for the selected trial. |
| **Observed so far: SAFE / WARNING / FAILURE** | Running counts for only the candidates reached by the playback slider. Future candidate classes are not included. |
| **Common boundary error** | Primary observation-only boundary error. Lower is closer under this estimator. An unavailable value is not zero. |
| **Native boundary error** | The workflow's separate native estimate. It is informative but must not replace or be pooled with the common score. |
| **Boundary discovery** | Whether the required adjacent class transitions were found. Discovery and error size are different: both transitions can be found even when the estimate is still coarse. |
| **Macro-F1 / balanced accuracy** | Saved classifier scores on the study's independent synthetic holdout. These describe that classifier evaluation, not the search labels or a real vehicle. |
| **Runtime** | Recorded trial workflow, boundary-scoring, and final holdout-scoring time. It is a synthetic-study measurement, not a production latency guarantee. |
| **Convergence warnings** | GPC optimizer notices that fitted values approached configured bounds. A warning alone does not mean the trial failed. |

Blank or `null` values mean unavailable; they are never interpreted as zero. The study and all metrics are synthetic and exploratory. They are not production RQ-02 validation, vehicle-safety evidence, or formally approved confirmatory research. OD-01, OD-09, and OD-10 remain open.

The class counts change as you step through playback. Boundary errors, discovery, holdout scores, runtime, and convergence warnings are final recorded trial results, so they stay fixed as the slider moves.

## Quick troubleshooting

- **The page does not open:** confirm the server is still running and use the same port shown in its launch command.
- **The study does not load:** confirm the backend virtual environment is installed and the frozen study folder is present.
- **A GPC map is unavailable:** check the replay status, then move the slider forward until the class-count gate is met.
- **The second plot is blank:** wait for the selected comparison trial to load; confirm the chosen strategy/benchmark, budget, and seed are available in the study.

## Architecture

```text
immutable study outputs
       │
       ├── manifest.json + final_summary.json + final_trials.csv
       ├── per-trial metrics JSON + workflow JSON
       └── artifact path/identity checks (SVG contents are not loaded)
              │
              ├── aggregation and paired-seed summaries
              ├── exact GPC holdout replay for confusion matrices
              └── Matplotlib figures → vector PDF
```

The loader enforces the frozen 720-trial design, checks manifest status, detects missing/duplicate/unexpected trial IDs, checks all six cells and seed pairings, associates metrics/workflow/CSV/SVG artifacts with trial identity, and reconciles CSV values with per-trial JSON and final summary means. Undefined JSON `null` or blank CSV metrics stay unavailable; they are never changed to zero. The loader checks SVG presence without loading SVG files.

Modules under `src/` separate data loading, validation, aggregation, paired statistics, classification replay, and plotting. The package is isolated under `research/red_team_poc/visualization/`; it is not imported by the production backend.

The interactive application uses `src/interactive/` for the read-only trial catalog, deterministic replay verifier, GPC state reconstruction, and local HTTP server. Its static HTML, CSS, and JavaScript live under `app/`. It reuses the frozen backend strategy/model implementation for verification and predictions; it does not modify or invoke the production API.

## Input data

Default input is `../results/final_30_paired_seed_v1/`, relative to the research package. The generator reads:

- `manifest.json`, `final_summary.json`, and `final_trials.csv`.
- The 720 per-trial `*-metrics.json` files and corresponding `*-workflow.json` files.
- Artifact names and existence for trial CSV and SVG outputs.

The manifest and per-trial JSON retain the study classification, strategy, benchmark, budget, seed, metric validity, transition discovery, class recalls, runtimes, and convergence warning counts. The figure manifest records an input digest and plotting-library versions. The replay cache is keyed by workflow/metrics hashes, frozen holdout resolution, software versions, and recorded source hashes.

## Install and run

Run from the repository root in PowerShell. The backend environment already provides Python 3.12 and scikit-learn for replay; install the visualization-only plotting/scientific dependencies once:

```powershell
& .\backend\.venv\Scripts\python.exe -m pip install -r .\research\red_team_poc\visualization\requirements.txt
```

Generate every Stage 1 figure with one command:

```powershell
& .\backend\.venv\Scripts\python.exe -m research.red_team_poc.visualization.src.generate_all
```

Outputs go to `research/red_team_poc/visualization/outputs/`. The generator refuses to write anywhere inside the final-study directory. It replays 720 holdout classifier fits the first time to reconstruct confusion matrices; this is not a rerun of the 720 search trials. It checks reconstructed classification metrics against the stored values and writes `reconstructed_holdout_confusions.json` as a verified cache. Subsequent runs reuse the cache when its inputs and versions still match. Use `--force-replay` to rebuild that cache. `--study-dir` and `--output-dir` can select other paths, provided output remains outside the immutable study directory.

## Generated figures

Every scientific figure is exported as a vector PDF. Paths below are relative to `outputs/`; the organized `OUTPUT_INDEX.md` is the navigation entry point.

| Figure | Content |
|---|---|
| `boundary_error_common` | Primary common observation-only boundary error for both benchmarks; mean, sample SD, and valid `n`. |
| `boundary_error_native` | Separate native workflow boundary error; never combined with the common score. |
| `boundary_discovery` | Common two-transition discovery rates and valid/unavailable metric counts by strategy/budget. |
| `classification_performance` | Macro-F1, balanced accuracy, and SAFE/WARNING/FAILURE recall from the saved independent holdout metrics. |
| `classification_confusion_matrices_reconstructed` | 24 benchmark × budget × strategy confusion matrices from replayed predictions on the frozen 31×31 synthetic holdout. |
| `paired_seed_distributions` | Per-seed common error by strategy and cell; Grid is shown as one fixed trajectory, not a 30-run distribution. |
| `paired_differences_vs_grid` | Per-seed strategy-minus-Grid common-error differences and unadjusted exploratory paired 95% t intervals. |
| `computational_efficiency` | Mean runtime by budget in separate linear/nonlinear panels (log scale, mean ± sample SD). Adaptive-workflow and final holdout-scoring warning counts use separate strategy panels so the smaller stage totals remain legible. |
| `evaluation_efficiency` | Per-seed primary boundary error against the actual evaluation attempts used, with cell means and sample SD. |

`figure_manifest.json` records the input digest, study status, figures, versions, holdout resolution, paired seeds, and statistical interval description. `reconstructed_holdout_confusions.json` records pooled counts, reconstruction provenance, and input fingerprints.

## Interactive explorer · Stage 2

The standalone explorer runs on `127.0.0.1` and uses only local study files and the already installed backend Python environment. It has no cloud, database, production API, GPU, or post-install internet dependency. It loads the manifest and 720-row summary catalog at startup; detailed workflow and metrics JSON are read only when a user selects a trial. The server keeps at most two selected workflows and eight reconstructed model states in its bounded caches.

Launch from the repository root in PowerShell:

```powershell
& .\backend\.venv\Scripts\python.exe -m research.red_team_poc.visualization.src.interactive.server --port 8765
```

Then open `http://127.0.0.1:8765/`. Add `--open` to ask the default browser to open the local page. Press Ctrl+C in the launch terminal to stop the server. The server binds to localhost by default.

### Select and replay an experiment

1. Choose a strategy, Linear or Nonlinear benchmark, budget 20/40/60, and one of seeds 202801–202830. Only combinations present in the completed study are selectable.
2. Use Play/Pause, Restart, Step back/forward, the iteration slider, and playback speed to follow the saved candidate sequence. The plotted sequence never interpolates or fabricates candidates. Future observed labels stay hidden until their recorded step.
3. Click a visible candidate or choose it in the candidate selector to inspect coordinates, recorded classification, execution and validation status, workflow phase, selection rationale/score, and associated workflow events. A blank score is shown as unavailable, not zero.
4. The summary panel shows the selected trial's recorded attempts, class counts, common and native boundary errors, holdout metrics, runtime, and warning count. A `null` metric remains unavailable.
5. Enable comparison and choose whether to compare algorithms or benchmarks. Algorithm comparison holds benchmark, budget, and seed fixed. Benchmark comparison holds strategy, budget, and seed fixed and loads the corresponding Linear or Nonlinear trial. The candidate paths and recorded summary metrics are shown side by side. Grid is deterministic for a given benchmark/budget; matching seed labels do not make Grid a stochastic trajectory.

### Interpret map and model layers

Reference regions and dashed contours come from the independent synthetic benchmark reference and are shown for explanation only. Filled circles and sequence labels are recorded trial observations. The next recorded candidate is outlined. The common observation-only final estimate, native workflow final estimate, and current reconstructed GPC contour have separate toggles and labels. The intermediate contour is a model visualization, not a recorded final experimental metric.

GPC probability, predicted-class, entropy, and acquisition layers are unavailable until all of these conditions hold:

- The selected GPC trajectory exactly replays against every saved candidate decision.
- The active Python, NumPy, SciPy, scikit-learn versions and recorded strategy/model source hashes match the frozen manifest.
- The observations available at the selected iteration meet the original reliability gate: all three classes, at least 12 observations, and at least two observations per class.

The server fits the recorded GPC wrapper using only observations through the selected iteration. Reference and holdout labels are not passed to model fitting or acquisition. Predictive probabilities are model estimates; entropy is `-sum(p log p)`; the two GPC acquisition maps use the original predictive-entropy or adjacent-class-probability score. The class reliability gate is shown before a map is available. A model state that cannot be verified is explicitly unavailable and does not disable recorded-data playback.

### Review captures

Representative screenshots are saved in `outputs/interactive/`. They show the completed 20-step trials for seed 202801; GPC maps are reconstructed from the observations visible at that step.

- [Main GPC boundary explorer, Linear](outputs/interactive/main-gpc-boundary-linear.png)
- [Random Search, Linear](outputs/interactive/random-search-linear.png)
- [Grid Search, Linear](outputs/interactive/grid-search-linear.png)
- [GPC Uncertainty with predictive entropy, Linear](outputs/interactive/gpc-uncertainty-linear.png)
- [GPC Boundary with acquisition score, Linear](outputs/interactive/gpc-boundary-acquisition-linear.png)
- [GPC Boundary, Nonlinear](outputs/interactive/gpc-boundary-nonlinear.png)
- [GPC Boundary and Grid comparison, Linear](outputs/interactive/algorithm-comparison-linear.png)
- [Linear versus Nonlinear benchmark comparison](outputs/interactive/benchmark-comparison-linear-nonlinear.png)

### Provenance, replay limits, and troubleshooting

The explorer distinguishes four sources: frozen recorded candidates/observations, verified deterministic proposal replay, reconstructed model predictions, and independent reference geometry. Exact replay checks source hashes and library versions, then recomputes proposals in saved order using only earlier recorded observations. If a version, source, or candidate decision differs, the UI switches to **recorded playback only** and disables reconstructed maps; it does not call that an exact replay. GPC maps are computed on demand and cached for up to eight selected iteration states. No holdout predictions or all-trial workflows are generated when the server starts.

- **Catalog will not load:** check that `manifest.json` and `final_trials.csv` are present and that the final study is still the complete frozen 720-trial study.
- **Selected trial is incomplete:** the selected workflow, metrics JSON, candidate CSV, or SVG artifact is missing or has a mismatched identity. The explorer reports the issue without modifying the study.
- **Exact replay unavailable:** check the reason shown in the status line. The original versions and file hashes are required for exact replay; recorded playback remains usable.
- **GPC layer unavailable:** move the slider forward until the recorded observations meet the class-count reliability gate, and confirm replay is verified.
- **Port already in use:** launch with another local port, for example `--port 8766`, and open the corresponding `127.0.0.1` URL.

Study status remains **Internal synthetic development study — formal research protocol approval pending**. These visualizations are not confirmatory RQ-02 validation, production integration, or real-world vehicle-safety evidence.

## Interpretation

- The common `observed-local-neighbor-midpoints-v2` score is the primary boundary result. Native workflow scoring has its own figure and cannot be substituted for or pooled with the common score.
- Error bars in boundary/classification/runtime plots show sample SD across the valid seed rows. Labels/counts preserve valid `n`.
- A null boundary error means a required transition was absent. In nonlinear Random Search at budget 20, seed 202821 lacks the SAFE/WARNING transition. Its score remains unavailable.
- Two-transition discovery and an error estimate are different outcomes; a trial may discover both while its point estimate is still coarse.
- Paired differences compare each stochastic strategy with the same seed’s Grid result. Grid is deterministic for a fixed benchmark/budget; its repeated rows are paired bookkeeping, not independent Grid trajectories. Intervals are unadjusted and exploratory, with no confirmatory significance claim.
- Holdout metrics are secondary diagnostics. Reconstructed confusion matrices use the saved ordered observations, recorded GPC wrapper/version and seed, independent reference labels, and 31×31 grid. Every replayed metric is checked against the stored per-trial metrics before counts are accepted. They describe classifier predictions, not search labels or vehicle safety.
- Runtime is the study’s recorded workflow, boundary-scoring, and final holdout-scoring total. The 23,717 warnings include adaptive workflow and holdout scoring fits. A convergence warning alone does not invalidate a trial.
- Synthetic findings are not production RQ-02 validation, real-world vehicle-safety evidence, or a universal strategy ranking.

## Reproducibility and limitations

The same immutable inputs, Python/scientific-library versions, and recorded Red-Team source files produce the same aggregates and figures. The generator checks the source/version prerequisites for confusion replay and fails if an exact replay cannot be established. Keep `requirements.txt`, the study manifest, generated `figure_manifest.json`, and verified replay cache with exported figures.

The study is synthetic, uses normalized two-dimensional benchmarks, and contains no CARLA or TwinLab Evaluation Engine outputs. The symmetric nearest-point score is resolution- and sample-density-sensitive. The confusion matrices are reconstructed because per-point predictions were not saved in the study. Figures support internal feasibility and scientific visualization only. OD-01, OD-09, and OD-10 remain open.

## Tests

From the repository root:

```powershell
& .\backend\.venv\Scripts\python.exe -m pytest -p no:cacheprovider .\research\red_team_poc\visualization\tests
& .\backend\.venv\Scripts\python.exe -m ruff check .\research\red_team_poc\visualization
& .\backend\.venv\Scripts\python.exe -m compileall -q .\research\red_team_poc\visualization
```
