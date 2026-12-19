# TwinLab AI — Standalone Frontend Application

Standalone React + TypeScript frontend for **TwinLab AI**, an Agentic Digital Twin Experimentation Platform for Autonomous Vehicle Testing.

## Stack

- React 19 + Strict TypeScript (`tsconfig.json` with `strict: true`)
- Vite 7
- React Router 6 (`createBrowserRouter`)
- Tailwind CSS 4 (`@tailwindcss/vite`)
- `lucide-react`

## Getting Started

1. Install dependencies:
   ```bash
   npm install
   ```

2. Configure environment variables (optional — defaults to isolated demo mock data):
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
   npm run build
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
The remaining workspace, including Assistant handoffs, stays in demo mode. No demo records
are imported. A live connection error never falls back to demo data.

Choose **Draft with Engineering Agent** in the live Registry to generate an offline proposal.
Review its parameters, metrics and run count before saving. See the
[review and acceptance API](../docs/api/engineering-agent.md) for details.

## Application Routes

- `/` — Engineering Command Center
- `/experiments` — Experiments Registry & 7-Step Experiment Studio
- `/scenarios` — Scenario Library & Staged Variant Generator
- `/simulation` — Simulation Workspace (CARLA Viewport Integration Boundary & Telemetry Replay)
- `/analytics` — Engineering Analytics & 3-Way Run Comparison
- `/failure-analysis` — Deterministic Evaluation & Failure Trace Investigation
- `/safety-boundaries` — AI Red-Team Safety Boundary Discovery
- `/engineering-memory` — Institutional Engineering Memory & Reproducibility Hashes
- `/assistant` — Bounded Engineering AI Assistant Workbench
