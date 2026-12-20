# Red-Team Agent Architecture

This directory documents the Red-Team Agent’s requirements, the implemented synthetic proof of concept (PoC), the proposed production architecture, and decisions that remain open. It is the architecture entry point; use the [research README](../../../research/red_team_poc/README.md) to run and interpret the synthetic work.

## Status at a glance

### Implemented and verified

- A backend Red-Team package at [`backend/app/modules/agents/red_team/`](../../../backend/app/modules/agents/red_team/), with domain values, search algorithms, application workflow/reporting, and a local synthetic execution adapter.
- Seeded Random Search, deterministic Grid Search, scrambled Sobol Search, standalone Latin Hypercube Search, GPC uncertainty sampling, and GPC boundary-focused sampling; candidate bounds/duplicate handling, attempt budgets, workflow records, and JSON/CSV/SVG reports.
- Linear and nonlinear synthetic benchmarks, independent synthetic references, and a completed 720-trial internal development study. The study is synthetic and exploratory; it is not production RQ-02 validation.
- A separately frozen 360-trial Sobol/LHS extension and six-strategy combined exploratory analysis. The original four-strategy result tree and findings remain separately preserved.
- A frontend Safety Boundaries page with mock data and live-request assumptions. It is not connected to a matching backend endpoint.

### Proposed or deferred

- Production Red-Team API, persistence, and integration with canonical Experiment, Scenario, Run, Simulation Hub, and Evaluation services.
- Durable user identity, authorization, review audit, Engineering Memory, CARLA/ROS 2 execution, and evidence-backed production boundaries.
- Physical parameter ranges, safety predicates, production boundary/error measures, and a frozen confirmatory RQ-02 protocol.

The synthetic implementation is a real backend package, but it is not a production service. It executes against synthetic labels only. The final study status is **“Internal synthetic development study — formal research protocol approval pending.”** OD-01, OD-09, and OD-10 remain open; no document here closes them.

## Role in TwinLab AI

The intended Red-Team Agent searches a bounded parameter space for conditions where a driving system changes evaluation class. In production it would select candidates and coordinate ordinary TwinLab experiment/run/evaluation workflows. It would not own simulator execution, canonical scenarios, or safety classification. The Evaluation Engine must remain authoritative for production labels. The separate Engineering Agent drafts engineering artifacts and is not part of the Red-Team search workflow.

## Architecture at a glance

```text
Implemented synthetic PoC
research CLI ──> Red-Team workflow ──> local synthetic adapter ──> synthetic oracle
                       │
                       ├── strategies and candidate selection
                       ├── observations, budget, and termination
                       └── estimates and JSON / CSV / SVG reporting

Proposed production path (dependencies and contracts are not implemented)
UI ──> versioned API ──> Red-Team application / algorithms
                           └── canonical Experiment / Run / Simulation Hub
                                   └── simulator and Driving Agent
                           └── Evaluation Engine ──> labels and evidence
                           └── Engineering Memory (FR-101; OD-16)
```

## Locations and navigation

- Backend PoC: [`backend/app/modules/agents/red_team/`](../../../backend/app/modules/agents/red_team/)
- Synthetic runner, scripts, and results: [`research/red_team_poc/`](../../../research/red_team_poc/)
- Research commands and artifact guide: [research README](../../../research/red_team_poc/README.md)
- Implemented behavior and source map: [research technical reference](../../../research/red_team_poc/docs/TECHNICAL_REFERENCE.md)
- Final internal study methods and findings: [experimental methodology](../../../research/red_team_poc/docs/EXPERIMENTAL_METHODOLOGY.md)
- Requirements and code evidence: [REQUIREMENTS_AND_TRACEABILITY.md](REQUIREMENTS_AND_TRACEABILITY.md)
- Current/target concepts and integration boundaries: [DOMAIN_AND_ARCHITECTURE.md](DOMAIN_AND_ARCHITECTURE.md)
- Implemented choices, proposals, and open questions: [DESIGN_DECISIONS.md](DESIGN_DECISIONS.md)
- Platform API and simulator boundaries: [architecture overview](../overview.md), [API interface](../../api/frontend-backend.md), [Simulation Hub boundary](../../integrations/simulation-hub.md), and [contract registry](../../../contracts/README.md)

## Current capabilities and boundaries

The PoC provides nine search strategies: Random, Grid, Sobol, Latin Hypercube, GPC
Uncertainty, GPC Boundary, Random Forest Uncertainty, Random Forest Boundary, and
Hybrid Adaptive Boundary Refinement. It includes a sequential synthetic workflow, local
interactive candidate review, eligibility gates for model-based search, common
observation-only and native boundary estimates, and reproducible result files. It does
not submit platform Runs, consult an Evaluation Engine, persist business entities to a
database, or enforce production identity/authorization. The frontend’s
`GET /red-team/{experimentId}` and candidate-review `PATCH` are client assumptions;
neither endpoint is registered in FastAPI.

## Suggested next steps

1. Resolve the governing SRS decisions and intended milestone scope before claiming product or confirmatory research acceptance.
2. Establish approved shared Experiment/Scenario/Run and Evaluation contracts, parameter capabilities, safety predicates, and production identity/authorization boundaries.
3. Confirm Simulation Hub, simulator, Driving Agent, and Engineering Memory responsibilities and delivery order, including FR-101/OD-16.
4. Design persistence, approval audit, async lifecycle, retries, and budget accounting against those contracts.
5. Connect the UI only to approved API contracts; remove mock-only assumptions from any production workflow.
6. Define and approve the real-simulation RQ-02 protocol under OD-09/OD-10 before presenting a confirmatory comparison.

These are planning dependencies, not authorization to build a production integration. Do not treat synthetic results as vehicle safety evidence or as a substitute for the required real workflow.
