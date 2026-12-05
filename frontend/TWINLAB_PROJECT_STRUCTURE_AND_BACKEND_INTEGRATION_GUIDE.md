# TwinLab AI — Project Structure & Incremental Backend Integration Guide

> **Document Status & Scope:** Technical Reference & Integration Blueprint  
> **Source of Truth:** Verified directly against `twinlab-frontend/` source files  
> **Important Notice:** No backend codebase (`backend/`), PostgreSQL database, Simulation Hub, simulator adapters, or AI agent runtime exists in this repository yet. All backend components and future API behaviors are explicitly labeled as **Planned**, **Not implemented**, or **Requires backend decision**.

---

## Table of Contents

- [Technology Stack (Verified vs. Target)](#technology-stack-verified-vs-target)
- [Document A — Current Project Structure](#document-a--current-project-structure)
- [Document B — Frontend Architecture & Data Flow](#document-b--frontend-architecture--data-flow)
- [Document C — Frontend–Backend Integration Map](#document-c--frontendbackend-integration-map)
- [Document D — Backend Integration Strategy, Part by Part](#document-d--backend-integration-strategy-part-by-part)
- [Document E — Recommended Backend Folder Structure](#document-e--recommended-backend-folder-structure)
- [Document F — Dependency Map & Implementation Order](#document-f--dependency-map--implementation-order)
- [Document G — Development Workflow & Integration Rules](#document-g--development-workflow--integration-rules)
- [Document H — Current Gaps, Risks, and Decisions](#document-h--current-gaps-risks-and-decisions)
- [Document I — Practical First Implementation Sprint](#document-i--practical-first-implementation-sprint)

---

## Technology Stack (Verified vs. Target)

### Frontend (Implemented — verified in `twinlab-frontend/package.json`)

| Layer | Technology | Version in `package.json` | Configuration / Usage |
|---|---|---|---|
| UI Library | React & React DOM | `^19.0.1` | StrictMode root in `src/main.tsx` |
| Language | TypeScript | `^5.8.2` | `strict: true`, `noUnusedLocals: true`, `noUnusedParameters: true` (`tsconfig.json`) |
| Build Tool | Vite | `^7.0.0` | `@vitejs/plugin-react` `^4.3.4`, `@` path alias (`vite.config.ts`) |
| Routing | React Router DOM | `^6.30.0` | `createBrowserRouter` in `src/app/router.tsx` |
| Styling | Tailwind CSS | `^4.1.4` | Official `@tailwindcss/vite` plugin (`^4.1.4`), `@import "tailwindcss";` in `src/styles/index.css` |
| Icons | Lucide React | `^0.546.0` | Engineering & navigation icons |
| Verification | `tsc`, `vite build`, Node Test Runner | Node `node:test` + Vite's bundled `esbuild` | Custom runner in `tests/run-tests.mjs` (`npm run lint`, `npm run build`) |

### Backend Target (Planned — `Not implemented` in repository)

| Layer | Target Technology | Status |
|---|---|---|
| Runtime | Python 3.12 | Not implemented |
| Web Framework | FastAPI | Not implemented |
| ORM | SQLAlchemy | Not implemented |
| Database | PostgreSQL 17 | Not implemented |
| Migrations | Alembic | Not implemented |
| Simulation Orchestration | Simulation Hub + CARLA / ROS 2 / Autoware / Siemens VSI adapters | Not implemented |

---

## Document A — Current Project Structure

### Complete Directory Tree (`twinlab-frontend/`)

```text
twinlab-frontend/
├── .env.example                                  # Env template: VITE_API_BASE_URL, VITE_USE_MOCK_DATA
├── .gitignore                                    # Standard Node/Vite ignores
├── index.html                                    # Dark-mode shell, Google Fonts (DM Sans, Plus Jakarta Sans, JetBrains Mono)
├── package.json                                  # Dependencies & npm scripts (dev, build, preview, lint)
├── package-lock.json                             # Locked npm dependency graph
├── tsconfig.json                                 # Strict TS config scoped to include: ["src"]
├── vite.config.ts                                # Vite + React + Tailwind v4 plugin + "@" alias
├── README.md                                     # Quick-start guide & route overview
├── public/
│   └── twinlab-mark.svg                          # Browser favicon mark
├── tests/
│   ├── integration-remediation.test.ts           # Unit + integration tests (mock & live API modes)
│   └── run-tests.mjs                             # esbuild + node --test dual-mode runner
└── src/
    ├── main.tsx                                  # React 19 createRoot mount + global CSS import
    ├── vite-env.d.ts                             # Vite client env type declarations
    ├── app/
    │   ├── App.tsx                               # Wraps RouterProvider in TwinLabProvider
    │   ├── router.tsx                            # Route definitions for all 9 sections + fallback
    │   └── layouts/
    │       └── MainLayout.tsx                    # Responsive shell, sidebar, header, feedback toast, AI drawer, error/loading gates
    ├── components/
    │   ├── layout/
    │   │   ├── EngineeringAgentDrawer.tsx        # Collapsible right-hand Engineering AI drawer
    │   │   ├── Header.tsx                        # Sticky topbar, view title, active context code, runner status, drawer toggle
    │   │   └── Sidebar.tsx                       # Primary nav links, active experiment selector, backend/demo footer
    │   └── ui/
    │       ├── BrakingPhysicsDiagram.tsx         # SVG reaction-delay + braking distance vs. clearance chart
    │       ├── ErrorBoundary.tsx                 # React class ErrorBoundary for route views
    │       ├── ExperimentLifecycleDiagram.tsx    # SVG state machine diagram (DRAFT → COMPLETED / FAILED loop)
    │       ├── Primitives.tsx                    # Button, SurfacePanel, SectionHeader, StatusLabel, TooltipHint, MetricCell, EmptyState, DemoOriginNotice
    │       ├── SafetyBoundaryPlot.tsx            # Interactive Speed × Friction SVG scatter plot
    │       ├── ScenarioSchematic.tsx             # Procedural SVG schematic per scenario category/weather
    │       ├── SimulationViewportCanvas.tsx      # Top-down & perspective chase CARLA telemetry replay SVG viewport
    │       └── TelemetryLineChart.tsx            # Interactive SVG time-series chart with hover inspection & threshold marker
    ├── features/
    │   ├── analytics/
    │   │   └── AnalyticsPage.tsx                 # KPI summary, searchable run table, 3-way side-by-side comparison
    │   ├── assistant/
    │   │   ├── AssistantPage.tsx                 # Full-screen Engineering AI formulation workbench & safety guardrails
    │   │   └── services/
    │   │       └── assistantService.ts           # Assistant message history & draft formulation API adapter
    │   ├── dashboard/
    │   │   └── DashboardPage.tsx                 # Command center, primary investigation, pending gate queue, loop activity
    │   ├── engineering-memory/
    │   │   └── EngineeringMemoryPage.tsx         # Institutional findings ledger & reproducibility hash archive
    │   ├── experiments/
    │   │   ├── ExperimentsPage.tsx               # Tab switcher between Registry and Studio views
    │   │   ├── components/
    │   │   │   ├── ExperimentsRegistryView.tsx   # Experiment list, filters, quick-create form, detail inspector
    │   │   │   └── ExperimentStudioView.tsx      # 7-step experiment configuration wizard & live blueprint panel
    │   │   └── services/
    │   │       └── experimentsService.ts         # Experiment CRUD + approval API adapter
    │   ├── failure-analysis/
    │   │   └── FailureAnalysisPage.tsx           # Deterministic KPI scorecard, physics diagram, timeline, AI explanation
    │   ├── safety-boundaries/
    │   │   └── SafetyBoundariesPage.tsx          # Red-Team boundary map, escalation path, candidate engineer review gate
    │   ├── scenarios/
    │   │   ├── ScenariosPage.tsx                 # Scenario library grid, details panel, staged variant generator
    │   │   └── services/
    │   │       └── scenariosService.ts           # Scenario list & variant creation API adapter
    │   └── simulation/
    │       ├── SimulationPage.tsx                # Telemetry scrubber, replay playback, VSI/CARLA interface panel, run event log
    │       └── services/
    │           └── simulationService.ts          # Simulation runs API adapter
    ├── hooks/
    │   ├── useTwinLab.tsx                        # Global workspace provider, async loader, mutations, optimistic state, feedback
    │   └── useTwinLabNavigation.ts               # Cross-page navigation helpers (Studio, Simulation, Failure Analysis, AI drafts)
    ├── lib/
    │   ├── experimentLogic.ts                    # Pure functions: draft builder, validation/approval transitions, candidate review state
    │   ├── format.ts                             # Weather formatting, timestamps, next EXP code generator, fallback run events
    │   ├── types.ts                              # Canonical TypeScript domain interfaces
    │   └── validation.ts                         # Client-side validation checks across Schema, Parameters, Simulation Hub, VSI
    ├── services/
    │   ├── api.ts                                # Centralized fetch HTTP client, auth header hook, FastAPI error parser, timeout/abort
    │   ├── mockData.ts                           # Deterministic wet-braking/pedestrian demonstration dataset & mock agent generator
    │   └── workspaceService.ts                   # Workspace-level API adapter (Red-Team, Engineering Memory, Alerts, Activity)
    └── styles/
        └── index.css                             # Tailwind CSS v4 import, font variables, grid backgrounds, scrollbar styling
```

### Directory & Module Responsibilities

| Folder / File | Responsibilities | Depends On | Used By | Status | Modify When Adding a Feature? |
|---|---|---|---|---|---|
| `src/app/` | App bootstrap (`App.tsx`), route map (`router.tsx`), and application shell (`MainLayout.tsx`) | `hooks/useTwinLab`, `components/layout/*`, all feature pages | `src/main.tsx` | **Implemented** | Only when adding a new top-level route or shell-level chrome |
| `src/components/layout/` | Persistent navigation (`Sidebar.tsx`), topbar (`Header.tsx`), and global AI side panel (`EngineeringAgentDrawer.tsx`) | `hooks/useTwinLab`, `hooks/useTwinLabNavigation`, `components/ui/Primitives` | `MainLayout.tsx` | **Implemented** | Only when adding a new sidebar item or header action |
| `src/components/ui/` | Reusable UI primitives, SVG engineering visualizations, telemetry charts, and `ErrorBoundary` | `lib/types`, `lib/format` | Feature pages & layout components | **Implemented** | Add shared domain-agnostic widgets or engineering visualizations here |
| `src/features/` | Vertical feature slices containing pages, feature-only components, and feature HTTP services | `hooks/*`, `components/ui/*`, `lib/*`, `services/api.ts` | `src/app/router.tsx`, `hooks/useTwinLab.tsx` | **Partially implemented** (UI complete; services switch mock/live) | **Primary place** to add/extend feature views and feature service calls |
| `src/hooks/` | Workspace state provider (`useTwinLab.tsx`) and route+context helpers (`useTwinLabNavigation.ts`) | `services/*`, `features/*/services/*`, `lib/*` | Feature pages, `MainLayout`, `Sidebar`, `Header`, `EngineeringAgentDrawer` | **Implemented** | Update when introducing new global entities or cross-view workflows |
| `src/lib/` | Domain types (`types.ts`), pure state transitions (`experimentLogic.ts`), validation (`validation.ts`), formatters (`format.ts`) | None (zero React/HTTP imports) | Hooks, services, components, tests | **Implemented** | Update whenever domain schemas or pure business rules change |
| `src/services/` | HTTP client (`api.ts`), cross-cutting endpoints (`workspaceService.ts`), demo fixtures (`mockData.ts`) | `lib/types` | `hooks/useTwinLab.tsx`, feature services | **Partially implemented** (`mockData.ts` bridges absent backend) | Update `api.ts` for auth/global HTTP rules; `workspaceService.ts` for cross-domain endpoints |
| `src/styles/` | Dark theme tokens, font variables, engineering grid utility classes | Tailwind v4 | `src/main.tsx` | **Implemented** | Rarely; preserve existing design tokens |
| `tests/` | Unit and service integration verification in both mock and live HTTP modes | `src/lib/*`, `src/services/*`, `src/features/*/services/*` | Developers / CI | **Implemented** (Node logic & service contract tests) | Extend whenever adding pure logic or API service contracts |

### Why Feature-Based Organization Matters

TwinLab AI keeps feature pages, feature-only components (such as `ExperimentsRegistryView.tsx` and `ExperimentStudioView.tsx`), and feature HTTP adapters (`features/<name>/services/<name>Service.ts`) inside `src/features/<feature>/` for clear ownership:

- **Clear backend module mapping:** Each folder in `src/features/` corresponds cleanly to a future FastAPI domain module (`experiments`, `scenarios`, `simulation`, etc.).
- **Controlled sharing:** Components are promoted to `src/components/ui/` only when reused across multiple features (e.g., `TelemetryLineChart`, `ScenarioSchematic`).
- **Decoupled HTTP boundaries:** Pages and UI components never import `apiClient` or `mockData.ts` directly; they invoke actions and read state through `useTwinLab()` and `useTwinLabNavigation()`.

### The Nine Application Sections & Routes

Verified from `src/app/router.tsx` and `src/components/layout/Sidebar.tsx`:

| # | Section | Route | Sidebar Group | Main Component | Primary Responsibilities |
|---|---|---|---|---|---|
| 1 | **Dashboard** | `/` | Command & Registry | `DashboardPage` (`src/features/dashboard/DashboardPage.tsx`) | Primary Digital Twin investigation card, pending Approval Gate list, workspace KPIs, closed-loop timeline, recent experiments |
| 2 | **Experiments** | `/experiments` | Command & Registry | `ExperimentsPage` (`src/features/experiments/ExperimentsPage.tsx`) | Switches between `ExperimentsRegistryView` (list, filter, quick-create, run links) and `ExperimentStudioView` (7-step configuration & approval wizard) |
| 3 | **Scenarios** | `/scenarios` | Command & Registry | `ScenariosPage` (`src/features/scenarios/ScenariosPage.tsx`) | Searchable/filterable scenario library, road/weather schematics, duplication, and 3-stage variant generation (`basic`, `intermediate`, `advanced`) |
| 4 | **Simulation** | `/simulation` | Design & Execution | `SimulationPage` (`src/features/simulation/SimulationPage.tsx`) | Recorded run selector, `SimulationViewportCanvas` (top-down & chase telemetry replay), time scrubber, Vehicle/VSI sync drawer, event timeline |
| 5 | **Analytics** | `/analytics` | Agents & Verification | `AnalyticsPage` (`src/features/analytics/AnalyticsPage.tsx`) | Cross-run aggregate KPIs, filterable run table, side-by-side comparison of up to 3 runs including reproducibility hashes |
| 6 | **Failure Analysis** | `/failure-analysis` | Agents & Verification | `FailureAnalysisPage` (`src/features/failure-analysis/FailureAnalysisPage.tsx`) | Deterministic Evaluation Engine KPIs, `BrakingPhysicsDiagram`, speed/TTC/lane charts, Normal→Abnormal→Failure trace, AI causal summary & recommended follow-up |
| 7 | **Safety Boundaries** | `/safety-boundaries` | Agents & Verification | `SafetyBoundariesPage` (`src/features/safety-boundaries/SafetyBoundariesPage.tsx`) | Red-Team `SafetyBoundaryPlot` (Speed × Friction), escalation chain, selected probe inspector, candidate review gate (`Approve for Queue` / `Dismiss`) |
| 8 | **Engineering Memory** | `/engineering-memory` | Agents & Verification | `EngineeringMemoryPage` (`src/features/engineering-memory/EngineeringMemoryPage.tsx`) | Searchable institutional findings ledger linked to evidence runs + archived snapshot hash table |
| 9 | **Assistant** | `/assistant` | Agents & Verification | `AssistantPage` (`src/features/assistant/AssistantPage.tsx`) | Full-screen Engineering AI prompt workbench, memory citations, tool-call preview, structured draft review & Studio handoff |

Fallback route: `*` redirects to `/` (`Navigate to="/" replace`).

---

## Document B — Frontend Architecture & Data Flow

### Internal Architecture Layers

1. **Entry Point (`src/main.tsx` → `src/app/App.tsx`):** Mounts React 19 `StrictMode`, imports `src/styles/index.css`, wraps `RouterProvider` inside `TwinLabProvider`.
2. **Router & Shell (`src/app/router.tsx` → `src/app/layouts/MainLayout.tsx`):**
   - Renders persistent `Sidebar` (desktop sticky, mobile modal drawer), `Header`, feedback toast banner (`role="status"`), and optional `EngineeringAgentDrawer` (`390px` desktop panel or mobile dialog).
   - Guards `<Outlet />` with `isLoading` spinner card, `loadError` retry panel (`reloadWorkspace()`), and React `ErrorBoundary`.
3. **Workspace State (`src/hooks/useTwinLab.tsx`):**
   - Holds canonical arrays (`experiments`, `scenarios`, `runs`, `agentMessages`, `memoryEntries`, `alerts`, `loopActivity`), scoped `redTeamSession`, active pointers (`activeExperimentId`, `activeRunId`), UI toggles (`agentDrawerOpen`, `studioFocusMode`), feedback notifications, and loading/error state.
   - Uses mutable refs (`experimentsRef`, `scenariosRef`, `runsRef`) to avoid stale closures and React 19 state-updater race conditions during async validation/approval mutations.
   - Uses separate `AbortController` instances and monotonic sequence counters (`workspaceReqSeqRef`, `redTeamReqSeqRef`, `saveSeqRef`) to prevent out-of-order HTTP responses from overwriting newer UI selections.
4. **Navigation Helper (`src/hooks/useTwinLabNavigation.ts`):**
   - Encapsulates cross-view workflows: `openExperimentInStudio`, `openExperimentInSimulation`, `openRunInFailureAnalysis`, and `submitDraftToStudio` (which awaits `createDraftExperiment` before navigating to `/experiments`).
5. **Centralized HTTP Client (`src/services/api.ts`) & Domain Services:**
   - All network traffic passes through `apiClient` (`get`, `post`, `put`, `patch`, `delete`).
   - Services (`workspaceService`, `experimentsService`, `scenariosService`, `simulationService`, `assistantService`) branch cleanly on `USE_MOCK_DATA` so UI components stay independent of mock fixtures.
6. **Pure Logic & Types (`src/lib/`):**
   - `types.ts` defines the frontend domain model.
   - `experimentLogic.ts`, `validation.ts`, and `format.ts` keep deterministic calculations pure and testable outside React.

### Diagram A — Current Frontend Architecture

```mermaid
flowchart TB
    Entry["main.tsx -> App.tsx"] --> Provider["TwinLabProvider (src/hooks/useTwinLab.tsx)"]
    Entry --> Router["createBrowserRouter (src/app/router.tsx)"]
    Router --> Layout["MainLayout (Sidebar, Header, ErrorBoundary, EngineeringAgentDrawer)"]
    Layout --> Pages["Feature Pages (src/features/*)"]
    Pages --> SharedUI["Shared UI & SVG Charts (src/components/ui/*)"]
    Pages --> NavHook["useTwinLabNavigation"]
    NavHook --> Provider
    Pages --> Provider

    Provider --> PureLib["Pure Domain Logic (src/lib/experimentLogic, validation, format, types)"]
    Provider --> Services["Service Layer (workspaceService + features/*/services/*)"]
    Services --> MockCheck{"USE_MOCK_DATA === true?"}
    MockCheck -->|Yes| MockData["src/services/mockData.ts"]
    MockCheck -->|No| ApiClient["src/services/api.ts (fetch, Bearer auth, timeout, FastAPI error parser)"]
    ApiClient --> FastAPIFuture["Future FastAPI Backend (Not implemented)"]
```

### Diagram B — Current User Action & Data Flow (Example: Studio Edit → Validate → Approve)

```mermaid
sequenceDiagram
    actor Engineer
    participant View as ExperimentStudioView
    participant Hook as useTwinLab
    participant Logic as experimentLogic & validation
    participant Service as experimentsService
    participant Client as apiClient (src/services/api.ts)
    participant API as FastAPI Backend (Future)

    Engineer->>View: Edits objective / parameter range (Steps 1-4)
    View->>Logic: evaluateValidationChecks(next)
    View->>Hook: updateLocalDraftExperiment(checked) (synchronous state update)
    Note over View: 700ms debounce timer starts (wizard step remains stable)
    View->>Hook: createOrUpdateExperiment(checked, silentSuccess)
    Hook->>Service: create() if isPersisted===false else update()
    Service->>Client: POST /experiments or PUT /experiments/{id}
    Client->>API: HTTP JSON + Bearer token + AbortSignal
    API-->>Client: 200/201 Experiment JSON (or 422/500 error)
    Client-->>Hook: Confirmed Experiment (sets isPersisted: true)
    Hook-->>View: Syncs metadata without resetting active wizard step

    Engineer->>View: Clicks "Run Validation" (Step 5)
    View->>Hook: validateExperiment(id, draft)
    Hook->>Logic: computeValidationResult(target)
    Hook->>Service: PUT /experiments/{id} (status="VALIDATED")

    Engineer->>View: Clicks "Approve & Queue Experiment" (Step 6)
    View->>Hook: approveAndQueueExperiment(id, draft)
    Hook->>Logic: computeApprovalPayload(target, "Maya Akl")
    Hook->>Service: POST /experiments/{id}/approve
    API-->>Hook: Experiment (status="QUEUED")
    Hook-->>View: Advances Studio to Step 7 + notifies engineer
```

### Diagram C — Intended Future Backend & Simulation Architecture

```mermaid
flowchart LR
    React["React Frontend (twinlab-frontend)"] -->|HTTP JSON / Bearer JWT| FastAPI["FastAPI API (/api/v1) [Planned]"]
    FastAPI --> Modules["Domain Modules: experiments, scenarios, runs, telemetry, evaluation, engineering_memory [Planned]"]
    Modules --> PG[("PostgreSQL 17 [Planned]")]

    FastAPI --> Agents["AI Agents Layer: Engineering AI & Red-Team [Planned]"]
    Agents -->|Validated drafts / candidate probes only| Modules

    FastAPI --> Hub["Simulation Hub [Planned]"]
    Hub --> Adapter["Simulator-Neutral Adapter Interface [Planned]"]
    Adapter --> CARLA["CARLA + ROS 2 / Autoware [Planned]"]
    Adapter --> VSI["Innexis / Siemens VSI Fabric [Planned]"]
    Adapter --> Amesim["Simcenter Amesim* Candidate [Future Optional]"]
```

> **Architectural Boundary:** The React frontend **never** communicates directly with CARLA, ROS 2, Autoware, Siemens VSI, PostgreSQL, or AI LLM providers. All orchestration, validation, persistence, and simulator communication sit behind FastAPI and the future Simulation Hub.

### Diagram D — Mock Mode vs. Live API Mode Behavior

#### Configuration (`src/services/api.ts`)
- `API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'`
- `USE_MOCK_DATA = import.meta.env.VITE_USE_MOCK_DATA !== 'false'`
  - **Mock Mode (Default):** Enabled unless `VITE_USE_MOCK_DATA` is explicitly set to `"false"`.
  - **Live API Mode:** Enabled **only** when `VITE_USE_MOCK_DATA="false"`.

#### Behavioral Comparison

| Aspect | Mock Mode (`VITE_USE_MOCK_DATA !== "false"`) | Live API Mode (`VITE_USE_MOCK_DATA === "false"`) |
|---|---|---|
| Initial State | Hydrated immediately from `src/services/mockData.ts` (`isLoading = false`, active `exp-024`, `RUN-024-037`) | Starts completely empty (`[]`, `redTeamSession = null`, `isLoading = true`); triggers `reloadWorkspace()` on mount |
| Red-Team Session Load | Resolves `INITIAL_RED_TEAM_SESSION` for `exp-024`, `null` for others | Calls `GET /red-team/{experimentId}` whenever `activeExperiment?.id` changes; `404` -> `null`, `5xx` -> `redTeamError` |
| Empty Backend Behavior | N/A (sample data populated) | Every page renders dedicated `<EmptyState>` or empty fallback notices without fabricating IDs or runs |
| Error Surfacing | Client validation errors only | `ApiError` surfaces via global `feedback` banner, `loadError` retry card, or `redTeamError` retry panel — **no silent fallback to `mockData.ts`** |
| Still Mock / Offline Features | All workspace entities, deterministic replay telemetry, `generateMockAgentResponse()` | Live CARLA video/control execution (`Live Start`, `Execute in CARLA`) remains intentionally disabled/offline until Simulation Hub exists |

---

## Document C — Frontend–Backend Integration Map

### Complete Service Endpoint Matrix

| Feature | Service Method | HTTP Method | Endpoint | Request Payload | Expected Response | Current Status |
|---|---|---|---|---|---|---|
| Workspace / Red-Team | `workspaceService.getRedTeamSession(experimentId, signal?)` | `GET` | `/red-team/{experimentId}` | None | `RedTeamSession` (or `404` → `null`) | Mocked for `exp-024`; Live HTTP ready; **Requires contract confirmation** |
| Workspace / Red-Team | `workspaceService.reviewRedTeamCandidate(sessionId, candidateId, decision, signal?)` | `PATCH` | `/red-team/sessions/{sessionId}/candidates/{candidateId}` | `{ decision: 'APPROVED_FOR_QUEUE' \| 'DISMISSED' }` | `RedTeamCandidateReviewResponse \| undefined` (`204` or promoted entities) | Mock returns empty `{ candidate: undefined }`; **Requires contract confirmation** |
| Engineering Memory | `workspaceService.listEngineeringMemory(signal?)` | `GET` | `/engineering-memory` | None | `EngineeringMemoryEntry[]` | Mocked; Live HTTP ready; **Requires contract confirmation** |
| Workspace Alerts | `workspaceService.listAlerts(signal?)` | `GET` | `/workspace/alerts` | None | `WorkspaceAlert[]` | Mocked; Live HTTP ready; **Requires contract confirmation** |
| Closed-Loop Activity | `workspaceService.listLoopActivity(signal?)` | `GET` | `/workspace/activity` | None | `LoopActivityEvent[]` | Mocked; Live HTTP ready; **Requires contract confirmation** |
| Experiments | `experimentsService.list(signal?)` | `GET` | `/experiments` | None | `Experiment[]` | Mocked; Live HTTP ready |
| Experiments | `experimentsService.create(payload, signal?)` | `POST` | `/experiments` | Full `Experiment` object (provisional) | `Experiment` (falls back to `payload` on empty `2xx`) | Mocked; Live HTTP ready; **Requires slim create DTO decision** |
| Experiments | `experimentsService.update(experimentId, payload, signal?)` | `PUT` | `/experiments/{experimentId}` | Full `Experiment` object | `Experiment` (falls back to `payload` on empty `2xx`) | Mocked; Live HTTP ready; **Requires `PUT` vs `PATCH` decision** |
| Experiments | `experimentsService.approveAndQueue(experimentId, updated, signal?)` | `POST` | `/experiments/{experimentId}/approve` | `{ approvedAt: string \| null, approvedBy: string \| null }` | `Experiment` (falls back to `updated` on empty `2xx`) | Mocked; Live HTTP ready; **Requires auth-derived approver decision** |
| Scenarios | `scenariosService.list(signal?)` | `GET` | `/scenarios` | None | `ScenarioDefinition[]` | Mocked; Live HTTP ready |
| Scenarios | `scenariosService.createVariant(variant, signal?)` | `POST` | `/scenarios` | `ScenarioDefinition` | `ScenarioDefinition` (falls back to `variant` on empty `2xx`) | Mocked; Live HTTP ready; **Requires dedicated `/variants` vs `POST /scenarios` decision** |
| Simulation Runs | `simulationService.listRuns(signal?)` | `GET` | `/runs` | None | `SimulationRun[]` | Mocked; Live HTTP ready; **Requires telemetry separation & filtering decision** |
| Simulation Runs | `simulationService.getRun(runId, signal?)` | `GET` | `/runs/{runId}` | None | `SimulationRun \| undefined` | Defined in service; **Not called by UI yet** |
| Assistant | `assistantService.listMessages(signal?)` | `GET` | `/assistant/messages` | None | `AgentMessage[]` | Mocked; Live HTTP ready; **Requires experiment/session scoping decision** |
| Assistant | `assistantService.submitObjective(prompt, context?, signal?)` | `POST` | `/assistant/draft` | `{ prompt: string, experimentId?: string, runId?: string }` | `AgentMessage` (with optional `proposedExperimentDraft`) | Mock uses `generateMockAgentResponse`; Live HTTP ready; **Requires contract confirmation** |

> **Local-Only Mutations (No HTTP Endpoint Defined):**
> - `setExperimentStatus(experimentId, status)` in `useTwinLab.tsx`: Updates local React state only. Exposed in context (`TwinLabContextValue`) with no backend endpoint (`Not defined`).
> - `duplicateScenario(scenarioId)` and `generateScenarioVariant(baseScenarioId, stage)` in `useTwinLab.tsx`: Currently synthesize variant fields client-side and call `scenariosService.createVariant(...)` (`POST /scenarios`).

### Method-Level Callers & Integration Notes

1. **`workspaceService.ts`**
   - `getRedTeamSession`: Called by `reloadRedTeamSession` inside `useTwinLab.tsx` whenever `activeExperiment?.id` changes. Returns `null` on `404`; rethrows `ApiError` on `5xx`/network failure.
   - `reviewRedTeamCandidate`: Called by `reviewRedTeamCandidate` in `useTwinLab.tsx` (triggered by `SafetyBoundariesPage.tsx`). In live mode, `useTwinLab` only adds `createdExperiment` / `createdRun` to state if the backend response returns them.
   - `listEngineeringMemory`, `listAlerts`, `listLoopActivity`: Called together in `reloadWorkspace()` inside `useTwinLab.tsx` on mount / retry.
2. **`experimentsService.ts`**
   - `list`: Called in `reloadWorkspace()`. Assumes non-paginated array `Experiment[]` today.
   - `create`: Called by `createDraftExperiment`, `createOrUpdateExperiment` (when `exp.isPersisted === false`), `validateExperiment` (if unsaved), and `approveAndQueueExperiment` (if unsaved). Callers: `ExperimentsRegistryView`, `ExperimentStudioView`, `ScenariosPage`, `FailureAnalysisPage`, `useTwinLabNavigation.submitDraftToStudio`.
   - `update`: Called by `createOrUpdateExperiment` (when persisted) and `validateExperiment` (when persisted). Sends the entire `Experiment` object via `PUT`.
   - `approveAndQueue`: Called by `approveAndQueueExperiment` (triggered in `ExperimentStudioView` Step 6 and `DashboardPage`). Sends `{ approvedAt, approvedBy }`; future authenticated backend should derive `approvedBy` from the JWT/session rather than trusting client payload.
3. **`scenariosService.ts`**
   - `list`: Called in `reloadWorkspace()`.
   - `createVariant`: Called by `duplicateScenario` and `generateScenarioVariant` (triggered in `ScenariosPage`). **Assumes** backend accepts client-assembled `ScenarioDefinition` fields (`id`, `code`, `defaultSpeedKmh`, etc.), which should later move to server-generated IDs/variants.
4. **`simulationService.ts`**
   - `listRuns`: Called in `reloadWorkspace()`. **Critical performance assumption:** currently assumes `telemetry[]` arrays are embedded inside every `SimulationRun` returned by `GET /runs`.
   - `getRun`: Defined for single-run hydration (`/runs/{runId}`), currently unused in hooks/pages. Ready for lazy telemetry loading in Phase 4.
5. **`assistantService.ts`**
   - `listMessages`: Called in `reloadWorkspace()`. Currently workspace-global rather than filtered by experiment/user.
   - `submitObjective`: Called by `sendAgentPrompt` (triggered by `AssistantPage` and `EngineeringAgentDrawer`). Sends `{ prompt, experimentId, runId }` to `POST /assistant/draft`.

### Central API Client Specification (`src/services/api.ts`)

| Capability | Exact Implementation |
|---|---|
| Base URL | `API_BASE_URL` strips trailing slashes and prepends normalized path (e.g., `http://localhost:8000/api/v1/experiments`). |
| Auth Tokens | `setAuthTokenProvider(provider)` registers a sync or async callback returning `string \| null`. If present and `Authorization` isn't already set, injects `Authorization: Bearer <token>`. |
| Request Serialization | `isJsonSerializableBody(body)` skips `undefined`, `null`, `string`, `FormData`, `Blob`, `URLSearchParams`, `ArrayBuffer`, and typed arrays. Plain objects/arrays get `Content-Type: application/json` and `JSON.stringify(body)`. |
| Timeouts & Cancellation | Creates internal `AbortController` with `DEFAULT_TIMEOUT_MS = 15000` (`options.timeoutMs` overridable). Forwards caller `signal` (including already-aborted signals). Maps `AbortError` to `ApiError(408, 'Request timed out or was cancelled', path)`. |
| Empty & Plain Responses | Returns `undefined` for `204`, `205`, or blank text bodies; returns raw string if non-JSON `2xx`; throws `ApiError(status, 'Server returned malformed JSON payload', path)` on broken JSON. |
| FastAPI Error Parsing | `parseErrorDetail()` inspects `payload.detail`, `payload.message`, `payload.error`, or plain text. Formats FastAPI/Pydantic 422 array items (`{ loc: [...], msg: "..." }`) into `"loc.path: msg; ..."`. |
| Network Failure | Non-HTTP rejections throw `ApiError(0, err.message, path)`. |

### Where to Update Frontend Files When an API Contract Changes

1. **`src/lib/types.ts`**: Update domain TypeScript interfaces (`Experiment`, `SimulationRun`, etc.).
2. **Feature or Workspace Service (`src/features/*/services/*.ts` or `src/services/workspaceService.ts`)**: Update HTTP method, URL path, query params, and introduce a small **mapper/adapter function** here if FastAPI returns `snake_case` or separate DTO shapes so React components continue using clean `camelCase` types.
3. **`src/hooks/useTwinLab.tsx`**: Update orchestration if endpoint splitting occurs (e.g., loading telemetry lazily on `selectRun` instead of eagerly in `reloadWorkspace`).
4. **`tests/integration-remediation.test.ts`**: Update mocked `fetch` payloads and assertions to lock the new contract.

---

## Document D — Backend Integration Strategy, Part by Part

Do **not** build the whole backend at once. Integrate one vertical slice at a time so mock mode keeps the team unblocked while completed slices switch onto PostgreSQL via FastAPI.

### Phase 0 — Backend Contract Preparation

Before writing FastAPI routes, align frontend and backend teams on a shared **OpenAPI 3.1 contract** (generated by FastAPI at `/docs` and `/openapi.json`):

1. **Entities & Primary Keys:** Confirm UUID vs prefixed string IDs (`exp-xxx`, `RUN-xxx`) vs integer IDs + unique human codes (`EXP-001`, `SCEN-001`). Note: `ExperimentStudioView` relies on matching `code` when an unsaved draft transitions to a server ID on first `POST`.
2. **Relationships:**
   - `Experiment` → `ScenarioDefinition` (`many-to-one` or optional FK `scenario_id`)
   - `SimulationRun` → `Experiment` (`many-to-one`, `experiment_id`, cascade rules)
   - `SimulationRun` → `ScenarioDefinition` (`many-to-one`, `scenario_id`)
   - `TelemetryPoint` → `SimulationRun` (`many-to-one`, `run_id`)
   - `RedTeamSession` → `Experiment` (`one-to-many` or `one-to-one`, `experiment_id`)
   - `EngineeringMemoryEntry` → `SimulationRun` / `Experiment`
3. **Payload Casing:** Decide `camelCase` Pydantic aliases vs `snake_case` JSON with frontend service-layer mappers (`Requires backend decision`).
4. **Enums & Units:** Speed (`km/h`), tire-road friction `μ` (`0.10–1.00`), distance (`m`), TTC (`s`), response latency (`ms`), VSI step (`ms`), lifecycle states (`DRAFT`, `VALIDATED`, `QUEUED`, `RUNNING`, `EVALUATING`, `ANALYZING`, `COMPLETED`, `FAILED`, `ARCHIVED`).
5. **Error Contract:** Standardize FastAPI `HTTPException(detail=...)` and Pydantic `422` validation arrays (already supported by `src/services/api.ts`).
6. **Authentication Plan:** Decide whether initial local development runs without auth or uses JWT Bearer tokens plugged into `setAuthTokenProvider(...)`.

### Phase 1 — Core Experiments

- **Database & Model:** SQLAlchemy `Experiment` model storing core metadata (`id`, `code`, `title`, `objective`, `status`, `author`, `approved_by`, `approved_at`, `target_runs`, `completed_runs`, timestamps) plus structured JSONB columns (or normalized tables) for `parameters`, `simulation_config`, `driving_agent_config`, `vsi_config`, `validation_checks`, `tags`. Wait on foreign-key constraint to `scenarios` until Phase 2 (make `scenario_id` nullable initially).
- **Schemas & Service:** Separate `ExperimentCreate`, `ExperimentUpdate`, `ExperimentApprove`, and `ExperimentRead` Pydantic v2 schemas. Enforce validation rules (`objective` length, speed/friction bounds, CARLA adapter presence, Amesim block) in the backend service layer — mirroring `src/lib/validation.ts` as defense-in-depth — and enforce valid lifecycle transitions (`DRAFT → VALIDATED → QUEUED`).
- **Router:** `GET /api/v1/experiments`, `POST /api/v1/experiments`, `PUT /api/v1/experiments/{id}` (or `PATCH`), `POST /api/v1/experiments/{id}/approve`.
- **Frontend Connection:** `ExperimentsRegistryView` and `ExperimentStudioView` already handle loading, empty, debounced save (`POST` for new, `PUT` for persisted), validation, and approval gate flows cleanly.

### Phase 2 — Scenarios

- **Database & Model:** `ScenarioDefinition` table (`id`, `code`, `title`, `category`, `description`, `road_type`, `map_name`, `weather`, `traffic_density`, `pedestrian_presence`, `sensor_disturbance`, `default_speed_kmh`, `default_friction`, `generation_stage`, `prior_runs_count`, `failure_rate_pct`, `last_tested_at`).
- **Fields Requiring Proposal Confirmation:** Confirm exact CARLA map names, sensor disturbance enum/taxonomy, whether `priorRunsCount`/`failureRatePct` are computed dynamically from `runs` or cached, and whether `POST /scenarios/{id}/variants` should replace client-side delta calculation.
- **Experiment–Scenario Link:** Add FK or validated reference from `experiments.scenario_id` to `scenarios.id` via Alembic migration.
- **Frontend Connection:** `ScenariosPage` and `ExperimentStudioView` Step 2 consume `scenariosService.list()` and `createVariant()`.

### Phase 3 — Simulation Runs

- **Critical Distinction:** **Creating/queuing a run record in PostgreSQL is separate from executing a simulation in CARLA.**
  - Phase 3 models `SimulationRun` (`id`, `experiment_id`, `scenario_id`, `run_number`, `status`, `speed_kmh`, `friction`, `weather`, `driving_methodology`, `vsi_synced`, `duration_sec`, `reproducibility_hash`, timestamps).
  - Status lifecycle: `QUEUED → RUNNING → COMPLETED | FAILED` (and optional `CANCELLED` if supported).
  - Add endpoints to list runs (`GET /runs`, filterable by `experiment_id`) and fetch one run (`GET /runs/{run_id}`).
- **Frontend Connection:** Feeds run tables in `ExperimentsRegistryView`, `SimulationPage`, `AnalyticsPage`, `FailureAnalysisPage`, and `EngineeringMemoryPage`.

### Phase 4 — Telemetry & Evaluation

- **Telemetry Storage & Performance:** Do **not** embed hundreds of `TelemetryPoint` rows inside every item returned by `GET /api/v1/runs`. Store telemetry samples in a dedicated `telemetry_points` table (or compressed Parquet/JSON blob referenced by `run_id`) and load them via `GET /api/v1/runs/{run_id}` or `GET /api/v1/runs/{run_id}/telemetry` when a user selects a run in `SimulationPage` or `FailureAnalysisPage`.
- **Evaluation Engine:** Compute deterministic `EvaluationKPIs` (`safety_score_pct`, `collision_detected`, `min_distance_m`, `min_ttc_sec`, `stopping_distance_m`, `target_stopping_distance_m`, `max_lane_deviation_m`, `brake_response_ms`, `outcome`) and `FailureTimelineEvent[]` deterministically on the backend from telemetry rather than letting clients alter KPIs.
- **Frontend Adjustment Needed in Phase 4:** Update `SimulationPage` / `FailureAnalysisPage` / `useTwinLab` to call `simulationService.getRun(runId)` if `run.telemetry` is omitted from the list response.

### Phase 5 — Simulation Hub & Simulator Integration (**Planned — Not Implemented**)

- **Why Backend-Mediated:** Browsers cannot spawn CARLA instances, speak ROS 2 DDS topics, or connect to Siemens VSI TCP fabric servers (`vsi-fabric.local:9001`).
- **Hub Architecture:**
  - FastAPI submits a run execution job to the **Simulation Hub** using a **simulator-neutral contract** (map, weather, friction, ego speed sweep, vehicle mass, `fixedDeltaSec`, `vsiConfig`, driving agent interface).
  - Pluggable adapters (`CarlaAdapter`, `Ros2Adapter`, `AutowareAdapter`, `VsiFabricAdapter`, future `AmesimAdapter`) translate the neutral contract into simulator-specific launch commands and stream/ingest telemetry back to FastAPI/PostgreSQL.
  - Decisions needed before Phase 5: job queue mechanism (Celery/Redis/ARQ vs FastAPI BackgroundTasks vs worker RPC), live progress updates (polling vs WebSockets/SSE), and reproducibility hash computation (scenario + seed + container/model digest).

### Phase 6 — AI Agents (**Planned — Not Implemented**)

- **Controlled Interface Rule:** AI agents (**Engineering Assistant**, **AI Red-Team**, **Driving AI**) must operate through validated service contracts and never execute raw SQL or bypass the Engineer Approval Gate to queue CARLA runs.
- **Workflows:**
  - **Engineering Assistant (`POST /assistant/draft`):** Reads `EngineeringMemory` + active experiment/run context → outputs `AgentMessage` with bounded `proposedExperimentDraft` + `toolCalls` marked `BLOCKED_REQUIRES_APPROVAL`. Frontend hands draft to `ExperimentStudioView` where human review occurs.
  - **AI Red-Team (`GET /red-team/{experiment_id}`, `PATCH /red-team/sessions/{id}/candidates/{cid}`):** Probes near safety transitions, writes `RedTeamBoundaryPoint[]` & `escalationChain`, and proposes `candidateScenarios` awaiting engineer sign-off (`APPROVED_FOR_QUEUE` / `DISMISSED`) before promotion to an `Experiment`/`SimulationRun`.
  - **Driving AI:** Selected via `drivingAgentConfig.methodology` (`baseline_rule`, `vision_action`, `vla_candidate`) and evaluated inside Simulation Hub runs.
  - **Engineering Memory:** Extracts structured lessons (`EngineeringMemoryEntry`) from evaluated runs (`aiAnalysis`, `contributingFactors`, `evidenceRefs`).

### Phase 7 — Remaining Application Views

Once Phases 1–4 (and optionally 6) are live:
- **Dashboard (`/`):** Wire `GET /workspace/alerts`, `GET /workspace/activity`, and aggregated `experiments` + `runs`.
- **Analytics (`/analytics`):** Uses `runs` + KPI summaries for 3-way run comparison (server-side summary endpoint optional later for large run counts).
- **Failure Analysis (`/failure-analysis`):** Uses single-run detail (`kpis`, `telemetry`, `failureTimeline`) + experiment `aiAnalysis`.
- **Safety Boundaries (`/safety-boundaries`):** Connects to Red-Team session & candidate review endpoints.
- **Engineering Memory (`/engineering-memory`):** Connects `GET /engineering-memory` + `runs` reproducibility hashes.
- **Assistant (`/assistant` & Drawer):** Connects `GET /assistant/messages` + `POST /assistant/draft`.

---

## Document E — Recommended Backend Folder Structure

> **Status:** Recommended target structure (`Not implemented`). Do not create these files during documentation work.

```text
backend/
├── pyproject.toml                       # Python 3.12, FastAPI, SQLAlchemy 2.x, Alembic, psycopg, pydantic-settings, pytest
├── alembic.ini                          # Alembic configuration
├── .env.example                         # DATABASE_URL, CORS_ORIGINS, JWT settings, ENV
├── migrations/
│   ├── env.py
│   └── versions/                        # Sequential Alembic database migrations
├── app/
│   ├── main.py                          # FastAPI app factory, CORS middleware, exception handlers, router mounting
│   ├── api/
│   │   └── v1/
│   │       ├── router.py                # Aggregates all v1 module routers under /api/v1
│   │       └── deps.py                  # Shared dependencies (DB session, optional current_user)
│   ├── core/
│   │   ├── config.py                    # Pydantic BaseSettings
│   │   ├── database.py                  # SQLAlchemy engine, SessionLocal, DeclarativeBase
│   │   ├── exceptions.py                # Domain exceptions mapped to HTTP status codes
│   │   └── logging.py                   # Structured logging setup
│   ├── shared/
│   │   ├── enums.py                     # Shared status/weather/methodology enums
│   │   └── schemas.py                   # Pagination / standard response wrappers
│   └── modules/
│       ├── experiments/                 # router.py, schemas.py, models.py, repository.py, service.py
│       ├── scenarios/                   # router.py, schemas.py, models.py, repository.py, service.py
│       ├── runs/                        # router.py, schemas.py, models.py, repository.py, service.py
│       ├── telemetry/                   # router.py, schemas.py, models.py, repository.py, service.py
│       ├── evaluation/                  # schemas.py, service.py (deterministic KPI & failure timeline engine)
│       ├── simulation_hub/              # contracts.py, orchestrator.py, adapters/ (carla, ros2, autoware, vsi)
│       ├── agents/                      # router.py, schemas.py, assistant_service.py, red_team_service.py, models.py
│       └── engineering_memory/          # router.py, schemas.py, models.py, repository.py, service.py
└── tests/
    ├── conftest.py                      # Ephemeral PostgreSQL / SQLite fixtures & TestClient
    ├── test_experiments.py
    ├── test_scenarios.py
    ├── test_runs_and_evaluation.py
    └── test_agents_and_red_team.py
```

### Architectural Rules for the Backend

1. **Why a Modular Monolith:** For a graduation engineering team, one FastAPI deployment with separated `app/modules/*` packages avoids microservice network overhead while preserving strict domain boundaries so `simulation_hub` or `agents` can be extracted into separate workers later if needed.
2. **Layer Ownership Inside Each Module:**
   - `router.py`: HTTP routing, status codes, dependency injection **only** — no SQL queries or business state transitions.
   - `schemas.py`: Pydantic v2 request/response contracts (source for OpenAPI).
   - `models.py`: SQLAlchemy ORM tables owned solely by that module.
   - `repository.py`: Database read/write persistence logic.
   - `service.py`: Domain business rules, lifecycle state transitions, validation gates, and cross-module coordination.
3. **Database Migrations:** Every schema change goes through `alembic revision --autogenerate` + manual review of `migrations/versions/` before applying (`alembic upgrade head`). Never mutate PostgreSQL tables manually.
4. **Simulator Isolation:** Only `app/modules/simulation_hub/adapters/` may import CARLA PythonAPI, `rclpy`, or VSI client libraries; core CRUD modules (`experiments`, `scenarios`, `runs`) must run cleanly on machines without CARLA or ROS 2 installed.

---

## Document F — Dependency Map & Implementation Order

### Module Dependency Graph

```mermaid
flowchart TD
    Core["Core (config, PostgreSQL, Alembic, CORS)"]
    Scen["scenarios"]
    Exp["experiments"]
    Runs["runs"]
    Tel["telemetry"]
    Eval["evaluation"]
    Mem["engineering_memory"]
    Hub["simulation_hub + adapters (Planned)"]
    Agents["agents: Assistant & Red-Team (Planned)"]

    Core --> Scen
    Core --> Exp
    Scen -.optional/FK.-> Exp
    Exp --> Runs
    Scen --> Runs
    Runs --> Tel
    Tel --> Eval
    Runs --> Eval
    Eval --> Mem
    Exp --> Mem
    Runs --> Hub
    Scen --> Hub
    Mem --> Agents
    Exp --> Agents
    Eval --> Agents
    Hub -.optional async execution.-> Agents
```

### Why Core Workflow Precedes Simulation Hub & AI Agents

Simulation Hub execution and AI agents both read and produce **Experiments, Scenarios, Runs, Telemetry, and Evaluation KPIs**. Implementing CRUD + PostgreSQL persistence + deterministic Evaluation first gives the team testable data, stable IDs, reproducible hashes, and working React pages before introducing simulator processes or LLM non-determinism.

### Milestone Roadmap

| Milestone | Backend Work | Frontend Work (`twinlab-frontend`) | Required API Contracts | Database Changes | Tests & Definition of Done (DoD) | Blockers / Dependencies |
|---|---|---|---|---|---|---|
| **M1: Core Foundation & Experiments** | FastAPI skeleton, health check, CORS, `experiments` module (`list`, `create`, `update`, `approve`) | Set `VITE_USE_MOCK_DATA="false"` locally (or partial env test); verify `ExperimentsRegistryView` + `ExperimentStudioView` | `GET/POST /experiments`, `PUT /experiments/{id}`, `POST /experiments/{id}/approve` | `experiments` table + initial Alembic migration | **Tests:** pytest CRUD + lifecycle gate tests; Studio save/validate/approve verified end-to-end.<br>**DoD:** Create → persist in PostgreSQL → reload page → experiment remains. | Contract agreement on IDs, casing, `PUT` vs `PATCH` |
| **M2: Scenarios & Links** | `scenarios` module (`list`, `create`, optional `/variants`), seed baseline scenarios, link `experiments.scenario_id` | Verify `ScenariosPage` library, filter, duplication, variant creation, Studio Step 2 binding | `GET /scenarios`, `POST /scenarios` | `scenarios` table + FK migration on `experiments` | **Tests:** Scenario CRUD + valid FK check.<br>**DoD:** Scenarios load from DB, new variant persists and binds to new Experiment. | Scenario taxonomy confirmation |
| **M3: Simulation Runs & Summary Views** | `runs` module (`list`, `get`), run creation on experiment approval or test seed | Verify `ExperimentsRegistryView` run list, `AnalyticsPage`, `SimulationPage` empty/populated selectors | `GET /runs`, `GET /runs/{runId}` | `simulation_runs` table (`experiment_id`, `scenario_id`) | **Tests:** Cross-experiment run queries + state checks.<br>**DoD:** Runs link accurately to Experiments/Scenarios; cross-exp selection works. | Decision on whether `GET /runs` omits heavy telemetry |
| **M4: Telemetry & Evaluation** | `telemetry` + `evaluation` modules; compute KPIs & `failureTimeline` from telemetry; ingest script/endpoint | Connect `SimulationPage` replay & `FailureAnalysisPage`; optionally call `simulationService.getRun(id)` lazily | `GET /runs/{runId}` (with telemetry + timeline) or `/runs/{runId}/telemetry` | `telemetry_points` + `evaluation_results` tables | **Tests:** Deterministic KPI physics unit tests (`ttc`, `stoppingDistance`, `outcome`).<br>**DoD:** Telemetry replay, charts, braking diagram, and failure timeline render from PostgreSQL. | Telemetry payload size & storage choice |
| **M5: Workspace Feeds & Memory** | `engineering_memory` + `/workspace/alerts` + `/workspace/activity` computed or stored feeds | Verify `DashboardPage` alerts/activity & `EngineeringMemoryPage` | `GET /engineering-memory`, `GET /workspace/alerts`, `GET /workspace/activity` | `engineering_memory_entries` (+ alerts/activity tables or queries) | **Tests:** Memory link resolution to `runs`.<br>**DoD:** Full Command Center and Memory ledger populated from DB with zero mock data. | M1–M4 complete |
| **M6: AI Assistant & Red-Team** | `agents` module: `/assistant/messages`, `/assistant/draft`, `/red-team/{experiment_id}`, candidate `PATCH` review + promotion | Connect `AssistantPage`, `EngineeringAgentDrawer`, and `SafetyBoundariesPage` | `GET /assistant/messages`, `POST /assistant/draft`, `GET /red-team/{id}`, `PATCH /red-team/sessions/{sid}/candidates/{cid}` | `agent_messages`, `red_team_sessions`, `red_team_points`, `red_team_candidates` | **Tests:** Candidate approval gate & promotion transaction tests.<br>**DoD:** Assistant proposes Studio draft; Red-Team candidate approval creates/links backend Experiment when promoted. | Prompting/LLM provider config; promotion contract |
| **M7: Simulation Hub & Adapters** | `simulation_hub` orchestrator, CARLA + ROS 2 + VSI adapter interface, background job execution & status updates | Enable live execution controls (`Live Start` / `Execute in CARLA`) & polling/WS run progress in `SimulationPage` | Execution trigger (`POST /experiments/{id}/launch` — planned) + status stream/poll | Job/worker status fields on `simulation_runs` | **Tests:** Mock adapter integration test + smoke run on CARLA host.<br>**DoD:** Approved Experiment launches real CARLA/VSI run, ingests telemetry, updates Evaluation & UI. | External CARLA / ROS 2 / VSI runtime environment |

---

## Document G — Development Workflow & Integration Rules

Follow this 10-step vertical workflow for **every new feature or milestone**:

1. **Review Requirements:** Check the graduation project specification and matching `twinlab-frontend/src/features/<feature>/` code.
2. **Define Entity & Lifecycle:** Write down DB fields, enums, foreign keys, and legal state transitions.
3. **Agree on OpenAPI Contract:** Confirm exact path, HTTP verb, status codes (`200`, `201`, `204`, `404`, `422`), and JSON property names before coding either side.
4. **Implement Model & Migration:** Add SQLAlchemy model in `backend/app/modules/<mod>/models.py` and generate/review an Alembic migration.
5. **Implement Service & Router:** Put validation and state transitions in `service.py`, persistence in `repository.py`, and thin HTTP endpoints in `router.py`.
6. **Test API Independently:** Verify via `pytest` + FastAPI Swagger UI (`http://localhost:8000/docs`) and PostgreSQL queries.
7. **Update Frontend Types & Services:** Adjust `src/lib/types.ts` and the feature service (`src/features/<mod>/services/*.ts`) only if the agreed OpenAPI contract differs from current frontend assumptions.
8. **Connect / Verify Components:** Test loading, empty DB (`0` rows), valid mutation, `422` validation failure, and `500` error display in the UI.
9. **Verify Vertical Workflow:** Run `npm --prefix twinlab-frontend run lint`, `npm --prefix twinlab-frontend run build`, `node twinlab-frontend/tests/run-tests.mjs`, and live browser checks against FastAPI + PostgreSQL.
10. **Update Documentation:** Record finalized endpoint shapes and any OpenAPI changes.

### Practical Tooling Setup

- **FastAPI OpenAPI / Swagger UI:** Run `uvicorn app.main:app --reload --port 8000`; use `/docs` to test endpoints interactively and export `/openapi.json` as the shared frontend/backend contract.
- **PostgreSQL 17 & Docker Compose (Recommended):** Run PostgreSQL in Docker Compose (`pgdata` volume + port `5432`) so every teammate tests against identical PostgreSQL 17 JSONB/enum behavior rather than SQLite differences.
- **Alembic:** Run `alembic upgrade head` on startup/CI before starting tests. Never edit applied migration files after pushing.
- **CORS Configuration:** Configure FastAPI `CORSMiddleware` to allow the Vite origin (`http://localhost:5173` from `twinlab-frontend/package.json` `dev` script).
- **Frontend Env Switching:**
  - Standalone demo mode (default): `VITE_USE_MOCK_DATA="true"`
  - Real backend integration: create `twinlab-frontend/.env` with `VITE_API_BASE_URL="http://localhost:8000/api/v1"` and `VITE_USE_MOCK_DATA="false"`, then restart `npm run dev`.
- **Frontend Verification Gate:** Before merging frontend changes:
  ```bash
  npm --prefix twinlab-frontend run lint
  npm --prefix twinlab-frontend run build
  node twinlab-frontend/tests/run-tests.mjs
  ```
- **Team Collaboration:** Pair one backend owner and one frontend owner per milestone. Require Swagger verification + frontend build/test pass before merging into the shared integration branch.

---

## Document H — Current Gaps, Risks, and Decisions

### Implementation Status Audit

#### 1. Confirmed Implemented (`twinlab-frontend/`)
- Complete 9-route React 19 + TypeScript + Tailwind v4 UI (`Dashboard`, `Experiments`, `Scenarios`, `Simulation`, `Analytics`, `Failure Analysis`, `Safety Boundaries`, `Engineering Memory`, `Assistant`).
- Centralized HTTP client (`src/services/api.ts`) supporting Bearer auth providers, `15s` timeouts, `AbortSignal`, `204`/empty bodies, and FastAPI `422` detail array parsing.
- Workspace state orchestration (`useTwinLab.tsx`) with empty-database safety (`EXP-001` baseline), debounced Studio saves (`POST` vs `PUT`), non-resetting Studio wizard steps, React 19 updater-safe validation/approval, and cross-experiment `selectRun`.
- Unit & service-contract verification suite (`tests/integration-remediation.test.ts` + `tests/run-tests.mjs`).

#### 2. Partially Implemented (Mock-Backed or Local-Only)
- All 5 service modules (`workspaceService`, `experimentsService`, `scenariosService`, `simulationService`, `assistantService`) implement HTTP calls for `VITE_USE_MOCK_DATA="false"`, but default to `src/services/mockData.ts` because no backend server exists.
- `generateMockAgentResponse()`, `duplicateScenario()`, and `generateScenarioVariant()` synthesize draft/variant payloads in the browser rather than running real AI/backend generators.
- `setExperimentStatus()` updates local React state only and has no backend API call.
- `simulationService.getRun(runId)` is defined but not yet wired into `SimulationPage` / `FailureAnalysisPage` (currently relies on `listRuns()` returning telemetry).

#### 3. Not Implemented
- Entire `backend/` FastAPI application, SQLAlchemy models, Alembic migrations, and PostgreSQL 17 schema.
- Real Simulation Hub orchestrator, CARLA runner, ROS 2 / Autoware bridges, Siemens VSI fabric client, and Amesim adapter (`Live Start` and `Execute in CARLA` buttons are intentionally disabled).
- Real LLM/Agent runtime for Engineering Assistant, AI Red-Team search loop, and Driving AI execution.
- User authentication / RBAC / multi-user workspace isolation (only the client hook `setAuthTokenProvider` exists).

### Backend Decisions Required Before Full Integration

| Decision Topic | Current Frontend Assumption | Why It Matters & What Depends On It | Status |
|---|---|---|---|
| **Payload Naming (`camelCase` vs `snake_case`)** | Services expect `camelCase` matching `src/lib/types.ts` | Python/FastAPI conventionally outputs `snake_case`; mismatch breaks every page unless Pydantic aliases or service mappers are used | `Requires backend decision` |
| **`PUT` vs `PATCH` for Experiments** | `experimentsService.update` sends full `Experiment` via `PUT /experiments/{id}` | Debounced Studio auto-save currently sends the full object; partial `PATCH` reduces payload risk of overwriting server fields | `Requires backend decision` |
| **Red-Team Candidate Promotion Lifecycle** | `reviewRedTeamCandidate` calls `PATCH /red-team/sessions/{sid}/candidates/{cid}` and expects optional `{ candidate, createdExperiment, createdRun }` | `SafetyBoundariesPage` shows `"Approved · Awaiting Backend Promotion"` vs `"Open Experiment"` button depending on this response | `Requires backend decision` |
| **Experiment Lifecycle Transitions** | Frontend enforces `DRAFT → VALIDATED → QUEUED` via `update` + `POST /experiments/{id}/approve`; `setExperimentStatus` is local-only | Server must enforce valid state machine transitions (`RUNNING`, `EVALUATING`, `ANALYZING`, `COMPLETED`, `FAILED`, `ARCHIVED`) | `Requires backend decision` |
| **Assistant Draft Endpoint Contract** | `POST /assistant/draft` takes `{ prompt, experimentId?, runId? }` and returns `AgentMessage` | `AssistantPage` and `EngineeringAgentDrawer` render `toolCalls`, `memoryCitations`, and `proposedExperimentDraft` | `Requires backend decision` |
| **Scenario Variant Generation Contract** | `duplicateScenario` & `generateScenarioVariant` build variants client-side and `POST /scenarios` | Server-owned generation (`POST /scenarios/{id}/variants`) is safer once AI-assisted / Red-Team scenario synthesis moves to backend | `Requires backend decision` |
| **Telemetry Storage & Lazy Retrieval** | `GET /runs` currently assumes embedded `telemetry[]` | Large 5–30s high-frequency runs will bloat `GET /runs`; switching `SimulationPage` & `FailureAnalysisPage` to fetch `getRun(runId)` solves scaling | `Requires backend decision` |
| **Simulation Submission vs Execution** | `POST /experiments/{id}/approve` transitions to `QUEUED` | Decide whether `approve` triggers background simulation automatically or requires a separate `launch` call once Simulation Hub exists | `Requires backend decision` |
| **Sync vs Async Operations & Live Updates** | Standard request/response HTTP (`GET`/`POST`/`PUT`/`PATCH`) | Long-running simulations and Red-Team searches need async job tracking + polling or WebSockets/SSE for `RUNNING` progress | `Requires backend decision` |
| **Bootstrap Endpoint vs 7 Parallel Calls** | `reloadWorkspace()` fires 7 parallel `GET` requests on startup | Works cleanly for MVP; optional `GET /workspace/bootstrap` or lazy per-route loading improves latency if datasets grow | `Requires backend decision` |
| **Authentication & Approver Identity** | Optional `setAuthTokenProvider`; `approveAndQueue` sends hardcoded `'Maya Akl'` | Production/multi-user grading needs JWT auth and server-derived `author`/`approvedBy` | `Requires backend decision` |

---

## Document I — Practical First Implementation Sprint

**Sprint Goal:** Deliver the first end-to-end PostgreSQL vertical slice without simulation runners or AI agents:  
**Create Experiment → Persist in PostgreSQL → Retrieve Experiment → Display & Edit in Frontend (`VITE_USE_MOCK_DATA="false"`).**

### 1. What to Inspect First
- Frontend contracts & validation:
  - `twinlab-frontend/src/lib/types.ts` (`Experiment`, `ParameterRange`, `SimulationConfig`, `DrivingAgentConfig`, `DigitalTwinVSIConfig`, `ValidationCheck`)
  - `twinlab-frontend/src/lib/validation.ts` (`evaluateValidationChecks`)
  - `twinlab-frontend/src/features/experiments/services/experimentsService.ts`
  - `twinlab-frontend/src/hooks/useTwinLab.tsx` (`reloadWorkspace`, `createOrUpdateExperiment`, `createDraftExperiment`, `validateExperiment`, `approveAndQueueExperiment`)
  - `twinlab-frontend/src/services/api.ts`

### 2. What to Agree On Before Writing Code
1. Confirm ID format (e.g., server UUID or client-compatible string ID) and `EXP-XXX` unique code generation rules.
2. Confirm JSON casing (`camelCase` Pydantic `alias_generator=to_camel` recommended initially to avoid touching frontend DTOs, or add mapper in `experimentsService.ts`).
3. Agree how workspace startup behaves during Sprint 1 while the other 6 endpoints (`/scenarios`, `/runs`, `/assistant/messages`, `/engineering-memory`, `/workspace/alerts`, `/workspace/activity`) are stubbed to return `200 []` (important: `reloadWorkspace()` runs `Promise.all` over all 7 endpoints and marks `loadError` if any of the 7 returns `404` or `500`!).

### 3. Backend Files to Create (Recommended Sprint 1 Scope)
- `backend/app/core/config.py`, `backend/app/core/database.py`, `backend/app/main.py` (with CORS for `http://localhost:5173`)
- `backend/migrations/versions/0001_create_experiments.py`
- `backend/app/modules/experiments/`: `models.py`, `schemas.py`, `repository.py`, `service.py`, `router.py`
- Temporary stub routers returning `[]` for `scenarios`, `runs`, `assistant/messages`, `engineering-memory`, `workspace/alerts`, `workspace/activity`, plus `404` on `/red-team/{id}` (so `reloadWorkspace()` and `reloadRedTeamSession()` succeed cleanly in Sprint 1).

### 4. Recommended Implementation Order
1. Start PostgreSQL 17 (Docker Compose) and configure `DATABASE_URL`.
2. Create SQLAlchemy `Experiment` model + Alembic migration (`alembic upgrade head`).
3. Implement Pydantic schemas (`ExperimentCreate`, `ExperimentUpdate`, `ExperimentApprove`, `ExperimentRead`).
4. Implement `ExperimentRepository` and `ExperimentService` (including validation & `DRAFT → VALIDATED → QUEUED` rules).
5. Mount `/api/v1/experiments` router and verify `GET/POST/PUT/POST approve` in Swagger `/docs`.
6. Mount temporary empty-array stub routes for the non-Sprint-1 workspace endpoints.
7. Set `VITE_USE_MOCK_DATA="false"` in `twinlab-frontend/.env` and launch `npm --prefix twinlab-frontend run dev`.

### 5. Testing & Parallel Frontend Work
- **Backend Verification:** Pytest tests covering empty `GET /experiments` (`[]`), `POST` persistence in PostgreSQL, `422` rejection on invalid objective/speed bounds, `PUT` update, and `POST /approve` gate enforcement (`400`/`422` if not validated).
- **Frontend Parallel Work:**
  - Verify existing tests (`npm --prefix twinlab-frontend run lint`, `npm --prefix twinlab-frontend run build`, `node twinlab-frontend/tests/run-tests.mjs`).
  - Browser-test Sprint 1 flow with `VITE_USE_MOCK_DATA="false"`:
    1. Empty workspace renders `<EmptyState>` on Dashboard and Experiments Registry.
    2. Click `"Create First Experiment Draft"` or `"New Experiment"`, edit Steps 1–4, verify debounced `PUT` & `"Save Draft"`.
    3. Refresh browser (`F5`) and verify the experiment reloads from PostgreSQL.
    4. Run Step 5 validation and Step 6 `"Approve & Queue Experiment"`; confirm status becomes `QUEUED`.

### 6. Sprint 1 Definition of Done
- `alembic upgrade head` creates `experiments` cleanly on a fresh PostgreSQL 17 database.
- FastAPI Swagger `/docs` and automated pytest suite pass for all 4 experiment endpoints.
- Frontend running with `VITE_USE_MOCK_DATA="false"` creates, updates, validates, approves, and reloads experiments from PostgreSQL across browser refreshes with zero console/API errors and no fallback to `mockData.ts`.
