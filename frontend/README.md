# TwinLab AI — F9 frontend

The React application includes the live Engineering AI Assistant, Registry and Studio.
The [research Explorer](../engineering-explorer/README.md) runs separately.

## Stack

- React 19 + Strict TypeScript (`tsconfig.json` with `strict: true`)
- Vite 7
- React Router 6 (`createBrowserRouter`)
- Tailwind CSS 4 (`@tailwindcss/vite`)
- `lucide-react`

## Getting Started

1. Install dependencies:
   ```bash
   npm ci
   ```

2. Optionally configure public frontend settings:
   ```bash
   cp .env.example .env
   ```
   - `VITE_API_BASE_URL`: Base URL for the FastAPI backend (default `http://localhost:8000/api/v1`).
   - `VITE_USE_MOCK_DATA`: Defaults to demo. Set to `"false"` to open live experiments by default.

3. Run local development server:
   ```bash
   npm run dev
   ```

4. Typecheck and build for production:
   ```bash
   npm run lint
   npm test
   node tests/run-tests.mjs
   npm run build
   npm run test:assistant
   ```

## Live Registry and Studio

Use Node 24 for the native TypeScript tests. Start the [Draft API](../docs/api/experiment-v1.md)
with an existing [development engineer](../docs/architecture/f9-task-03-persistence.md#local-development-identity).
Open **Experiments & Studio → Open live Registry**, or visit `/experiments?mode=live`.
No live credentials or database identifiers belong in Vite environment variables.

The Registry shows ten results per page with a one-record lookahead. Open a row to fetch its
current revision or choose **New draft**. Only explicit saves persist. Reloading a saved Studio
URL fetches the latest server revision. Leaving the page discards unsaved edits.
Scenario parameters support numeric lists and min/max pairs as JSON. The braking template
provides editable example values.

On a 409, select **Refresh and compare**, choose which local fields to keep and apply the
selections. Review the result before saving again. Scenarios are compared as one collection.
## Engineering AI Assistant

`/assistant` always uses F9. The Registry shortcut `/experiments?mode=live&draft=agent`
shares its review hook, planner selector, proposal panel and service. The legacy drawer
is labeled Demo and remains separate. A live connection failure never imports demo data.
Only the current objective is sent. The transcript and pending review are page-local.

Choose deterministic templates or explicitly select Gemini when the server reports
availability. Model selection stays on the server. Generation allows 45 seconds, other
requests default to 15. Cancelling or editing aborts the browser request and suppresses
late responses. Server work may continue. Review provenance, conditions, samples, units,
metrics and budget. Reject locally or explicitly save the reviewed snapshot. After an
uncertain save retry the same receipt. Success opens `/experiments?mode=live&draft=<uuid>`.
See the [review API](../docs/api/engineering-agent.md).

The browser test builds the app, runs local Edge via Playwright Core on a loopback
preview at port 15734, intercepts API calls and saves temporary screenshots. Set
`BROWSER_CHANNEL` for another installed Chromium channel. Lint runs TypeScript.
The legacy test harness exercises dormant HTTP branches only in an isolated test bundle.

## Application Routes

- `/` — Engineering Command Center
- `/experiments` — Experiments Registry & 7-Step Experiment Studio
- `/scenarios` — Scenario Library & Staged Variant Generator
- `/simulation` — Simulation Workspace (CARLA Viewport Integration Boundary & Telemetry Replay)
- `/analytics` — Engineering Analytics & 3-Way Run Comparison
- `/failure-analysis` — Deterministic Evaluation & Failure Trace Investigation
- `/safety-boundaries` — AI Red-Team Safety Boundary Discovery
- `/engineering-memory` — Institutional Engineering Memory & Reproducibility Hashes
- `/assistant` — Live F9 Engineering AI Assistant
