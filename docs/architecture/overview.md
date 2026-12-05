# TwinLab AI Architecture Overview

TwinLab AI is an engineering experimentation and simulation platform. The F9 Engineering
Foundation establishes the platform boundary and provisional contracts; it does not implement
business workflows or simulation execution.

## Application architecture

TwinLab is a modular monolith. The backend is one FastAPI application with module boundaries
for future capabilities such as experiments, scenarios, simulation, runs, evaluation, agents,
and engineering memory. These modules share one PostgreSQL service initially. F9 has not
created business tables or finalized a domain model.

The frontend is a separate React/TypeScript application. It calls the backend over the
versioned HTTP API. The current backend routes are `GET /api/v1/health` and
`GET /api/v1/health/ready`; future resource schemas are not implemented endpoints.

## Contract boundaries

- `contracts/api/v1/` contains current health response schemas and provisional resource
  contracts for Experiment, Scenario, Run, and Telemetry.
- `contracts/simulation/v1/` contains provisional simulator-independent submission and event
  envelopes for a future Simulation Hub.
- Contract identifiers are versioned. Breaking changes require a new contract/API major
  version; compatible optional extensions use the defined `extensions` objects.

The resource fields, lifecycle states, and extension governance remain provisional pending
domain review. See the [API interface](../api/frontend-backend.md) and
[Simulation Hub boundary](../integrations/simulation-hub.md).

## Simulation boundary

Simulator-specific software must remain behind the Simulation Hub and adapters. CARLA, ROS 2,
Siemens VSI, Amesim, and Siemens-hosted infrastructure are not required for local startup,
CI, or F9 development. A remote adapter may eventually run near a simulator installation and
communicate using versioned contracts; transport, authentication, deployment, and licensing
decisions are deferred.

## Local development topology

Docker Compose runs:

- React/Vite frontend
- FastAPI backend
- PostgreSQL 17

The database has a persistent named volume. Compose health checks gate backend startup on
PostgreSQL health and check the backend HTTP health endpoint. The frontend can render
independently of backend availability. Docker Compose is a development environment, not a
production deployment specification.
