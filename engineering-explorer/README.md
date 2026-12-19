# Engineering Agent Explorer

Local research and demonstration interface for the existing TwinLab Engineering Agent. Start with the deterministic baseline. No Google credentials, database, Docker or simulator are needed for the baseline, historical dashboard or automated tests.

## Features and architecture

- **Playground** submits an objective to the baseline or an explicitly selected Gemini model. Inspect the structured proposal, validation, mock scenario, parameter space and observed execution trace. Copy or download a completed research snapshot.
- **Benchmarks** compares recorded attempts by dataset, model, trial and scenario. Expand records for original objectives, scores and provenance.
- **Methodology** describes the workflow, scoring, sample sizes and engineering review boundary.

The React and TypeScript frontend in `web/` uses Vite to proxy `/explorer/api` to the dedicated FastAPI app in `server/main.py`. The app spawns an isolated Python process per streamed run. `server/worker.py` reads task events from the existing compiled graph in `backend/app/modules/agents/engineering_agent/`. The graph normalizes input, plans the experiment, validates the draft and prepares an in-memory mock scenario. `server/benchmarks.py` reads a fixed catalog under `backend/benchmarks/results/`. JSON export is browser-local.

## Scope and limitations

This standalone application has no connection to production F9 persistence, Registry, Studio, approval APIs or Simulation Hub execution. Drafts and mock identifiers are transient. Review engineering assumptions, constraints, units and run budgets separately. No point, validation flag or benchmark score establishes driving safety.

The baseline recognizes wet or rainy braking and otherwise uses a generic road scenario. Schema and deterministic checks do not measure objective fidelity. Small samples, repeated objectives, provider availability and changing models limit comparisons. Historical findings in Methodology refer to the checked-in study. Revisit them when changing the benchmark catalog.

Use the unauthenticated service on loopback only. Do not expose it on a shared network. Never put credentials in objectives, frontend configuration, screenshots or exported files.

## Run on Windows

Use Python 3.12, Node 24 with npm and Microsoft Edge for browser tests. Run each block in PowerShell from the repository root. Reuse the backend virtual environment when available. For a fresh checkout, create it and install the backend test dependencies once.

```powershell
py -3.12 -m venv .\backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -e "./backend[test]"
Set-Location .\engineering-explorer\web
npm.cmd ci
```

Start the Explorer API in the first terminal. For keyless verification remove credentials **before** starting the server. The optional manual instructions below cover live Gemini.

```powershell
$env:GOOGLE_API_KEY = $null
$env:GEMINI_API_KEY = $null
Set-Location .\engineering-explorer
$env:PYTHONPATH = (Resolve-Path ..\backend).Path
..\backend\.venv\Scripts\python.exe -B -m uvicorn server.main:app --host 127.0.0.1 --port 8011
```

Start the development UI in a separate terminal.

```powershell
Set-Location .\engineering-explorer\web
npm.cmd run dev
```

Open http://localhost:5174. Stop each server with Ctrl+C. The original baseline POST /explorer/api/v1/proposals remains available without credentials.

The Playground POSTs an objective (1–4000 characters), planner and optional model to /explorer/api/v1/executions/{uuid}. Fetch reads SSE frames from that response. DELETE on the same path requests cancellation. Run one Uvicorn instance because the active request map is process-local. Two concurrent executions are allowed. Each gets a fresh spawned process and a 45-second deadline. Cancellation stops the local process. An already submitted remote request may still consume quota.

Trace durations measure time between matching LangGraph task events in the worker. They exclude worker startup. Expand completed rows for selected state fields. A cancelled or failed run can end without a corresponding node finish event.

## Manual live Gemini smoke test

Stop the API and run these commands only in its PowerShell terminal before restarting Uvicorn. Keep the frontend in a separate terminal. Never enter credentials in the objective.

```powershell
$secret = Read-Host "Google API key" -AsSecureString
$env:GOOGLE_API_KEY = [Net.NetworkCredential]::new("", $secret).Password
Remove-Variable secret
```

Select Live LLM. Verify gemini-3.1-flash-lite is selected. Use a non-sensitive example and click Generate Proposal once. This sends the objective to Gemini and may incur charges. Check the four task pairs, validation, mock metadata and proposal. Optionally repeat with gemini-3.5-flash-lite. Provider failures should show an error without a baseline result. After testing stop Uvicorn, run `Remove-Item Env:GOOGLE_API_KEY` and restart for baseline-only use.

## Inspect the proposed parameter space

The chart reads the current proposal in the browser. Hover, tap or focus a point for its coordinates. One range produces a number line. Two ranges produce a numeric grid. For more ranges, choose X and Y to project over all remaining dimensions. Choosing the opposite axis swaps the pair. Changing axes does not submit a request.

The unique combination count multiplies the number of distinct values in each range using integer arithmetic. It assumes every combination is a candidate. The agent supplies the proposed run count independently. Points do not indicate execution or safety. Labels expand recognized unit suffixes such as kmh and mps. Unknown units are left unspecified.

The browser sorts each deduplicated range, then takes up to 24 evenly spaced indices on the number line or 16 by 12 on the grid, retaining extremes. The raw range preview shows the first 12 entries of each input. Dense or closely spaced values may overlap. Sampling does not change the counts.

## Historical benchmarks

Restart the Explorer API after upgrading from Phase 5 to register the new route. Select Benchmarks. The read-only endpoint `GET /explorer/api/v1/benchmarks` accepts dataset (timed, heldout or untimed), model (deterministic or a Gemini model ID), trial (two digits) and scenario (e.g. S01). Filters apply before aggregation. Sources describe the entire selected dataset. Trial numbers are local to each model. The baseline follows the trial number of its canonical source, so trial 02 and 03 filters omit it.

All files below live in `backend/benchmarks/results/`. For each timed or untimed stem the reader joins `.json` (scenario text) with `_evaluation_v2_1.json` (scores) on scenario ID and mode, checking model, success and validation. Held-out files contain the scores directly.

| Dataset | Included stems | Baseline source |
| --- | --- | --- |
| Timed | gemini_3_1_flash_lite_timed_trial_01, gemini_3_1_flash_lite_timed_trial_02, gemini_3_5_flash_lite_timed_trial_02, gemini_3_5_flash_lite_timed_trial_03, gemini_3_5_flash_timed_trial_01 | First listed |
| Held-out | gemini_3_1_flash_lite_heldout_trial_01, gemini_3_5_flash_lite_heldout_trial_01 | First listed |
| Untimed | gemini_3_5_flash_lite_trial_01 | Same trial |

Selection follows `visualize_final_results.py` for timed and held-out records. Tests compare against `final_visualizations/final_comparison.csv`. The earlier `visualizations/model_comparison.csv` covers a different trial selection. The initial 3.5 Flash Lite timed configuration-debug trial recorded ValidationError on every LLM attempt. It is excluded. Earlier evaluator versions and the duplicate untimed benchmark_results.json are excluded too.

All-attempt rates use the selected rows including failures. Adherence averages per-attempt fractions, with equal weight per attempt. Successful-only metrics condition on execution success. Incomplete metric coverage or zero eligible attempts yields N/A. Held-out records use the unversioned full-match check from benchmark_heldout.py and lack individual adherence scores. Trials with missing files, duplicate records or inconsistent IDs are omitted with a warning. The view never runs an evaluator or model.

## Research exports and Methodology

Restart the API after upgrading so the browser receives completion metadata. Generate a proposal and select Download JSON or Copy JSON. Clipboard access needs browser permission on localhost or HTTPS. Both actions use a single completed snapshot. Editing the objective, planner or model leaves the last completed snapshot intact. Starting another request clears it immediately. Failed, incomplete or cancelled executions cannot be exported.

The browser creates `twinlab-research-proposal-<execution-id>.json` without another model request. The `twinlab.explorer.research_proposal` schema version 1.0 includes the execution UUID, normalized objective, planner, configured model ID, draft, validation, mock scenario, sanitized task trace, UTC generation time and server elapsed milliseconds. Elapsed time includes worker startup. Node timings measure observed task intervals. The configured Gemini model ID does not identify a provider-internal revision.

The export has status `proposal_only`, with `simulation_executed` and `safety_verified` both false. It is independent of the canonical production Experiment v1 contract. Review the objective and generated content before sharing. Never submit secrets. The Methodology tab covers the graph, planning, parameter visualization, benchmark selection, limitations and human review boundary.

Failures show a public category and action in the Playground and trace. Missing credentials, authentication, permission, quota, timeout, transport and structured-output failures are distinguished when supported by exception evidence. Unknown provider failures remain unclassified. No raw exception text is forwarded. There is no automatic retry or baseline fallback. A cancelled or timed-out local worker is terminated and joined.

## Verify

Keep the keyless API running on port 8011. The browser test starts its own production preview on 127.0.0.1 port 15174 and closes it after testing. Set `EXPLORER_TEST_PORT` in the test terminal if using a different local API port. The test blocks live Gemini submissions, writes baseline JSON to the clipboard and saves screenshots to the ignored `engineering-explorer/test-results/` folder. Python tests mock the provider. Run the following from the repository root.

```powershell
$env:GOOGLE_API_KEY = $null
$env:GEMINI_API_KEY = $null
Push-Location .\backend
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider
Pop-Location
Set-Location .\engineering-explorer
$env:PYTHONPATH = (Resolve-Path ..\backend).Path
..\backend\.venv\Scripts\python.exe -B -m pytest server -p no:cacheprovider -q
..\backend\.venv\Scripts\ruff.exe check --no-cache server
Set-Location web
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit
npm.cmd run build
npm.cmd test
```

The frontend lint script runs TypeScript with additional unused-code and control-flow checks. If an old API lacks execution metadata, restart that Explorer API and generate a fresh proposal. If a port is occupied, identify its owner before stopping anything.
