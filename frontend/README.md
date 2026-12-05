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
   - `VITE_API_BASE_URL`: Base URL for the future FastAPI backend (default `http://localhost:8000/api/v1`).
   - `VITE_USE_MOCK_DATA`: Set to `"true"` to resolve API calls from `src/services/mockData.ts`.

3. Run local development server:
   ```bash
   npm run dev
   ```

4. Typecheck and build for production:
   ```bash
   npm run lint
   npm run build
   ```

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
