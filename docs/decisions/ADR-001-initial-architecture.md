# ADR-001: Initial Architecture

- **Status:** Proposed
- **Date:** 2026-11-29

## Context

TwinLab AI is at the beginning of development. The platform needs a maintainable foundation
that supports future engineering domains and simulator integrations without requiring external
simulation infrastructure during local development.

## Decision

### Application architecture

TwinLab AI will initially use a modular monolith. The backend will run as one FastAPI
application, while functionality is separated into clearly named modules. Microservices are
not introduced at this stage.

### Technology stack

The proposed stack is:

- React, TypeScript, Vite, Tailwind CSS, and React Router on the frontend
- Python 3.12 and FastAPI on the backend
- Pydantic and Pydantic Settings
- SQLAlchemy 2.x and Alembic
- PostgreSQL 17
- Docker and Docker Compose
- pytest and Ruff
- ESLint and the TypeScript compiler
- GitHub Actions

### Frontend/backend separation

The frontend and backend will be separate applications in their own directories and containers.
They communicate over HTTP. The backend exposes versioned API routes; frontend navigation and
feature modules remain independent of backend implementation details.

### Database

PostgreSQL is the selected database for local development and the initial application.
SQLAlchemy provides database access and Alembic provides schema evolution. F9 does not define
the final experiment, scenario, or run domain schema.

### Simulation boundary

Simulation functionality will be isolated behind a Simulation Hub and adapter interfaces.
Simulator-specific code must not enter core business modules. A mock adapter may be introduced
in a later milestone.

### Local development

Docker Compose is used to run the frontend, backend, and PostgreSQL locally. ROS 2, CARLA,
VSI, Amesim, and Siemens infrastructure are deliberately not dependencies of initial startup.

## Consequences

- The repository and application remain understandable in the early project phase.
- Module boundaries can evolve toward service extraction later if evidence justifies it.
- Local developers can run foundational software without proprietary simulator infrastructure.
- Cross-module database coupling remains possible and must be managed with clear module boundaries.
- A real simulator interface requires additional domain decisions and remains future work.

## Status

This decision is **Proposed** and requires team approval.
