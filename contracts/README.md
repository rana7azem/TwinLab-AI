# Contract registry

JSON Schemas in this directory use JSON Schema Draft 2020-12 and have stable, versioned `$id`
values. Contract versions are independent of package releases. Breaking changes require a
new major contract/API version; compatible additions should be optional. Schema changes must
be reviewed with their consumers.

## Status

Health and readiness schemas describe responses currently implemented by the backend.
[Experiment v1](../docs/api/experiment-v1.md) defines Draft requests and persisted response
shapes only. Scenario, Run, Telemetry, and Simulation Hub schemas are **provisional F9
contracts** only. They are not database models, API endpoints, or finalized business
requirements.

## Layout

- `api/v1/`: current health responses, Experiment wire contract and provisional payloads
- `simulation/v1/`: simulator-independent job submission and event envelopes
- `events/`: reserved for future domain/event contracts

Resource objects reject unknown top-level properties to catch mistakes. Where declared, values under
`extensions` are the forward-compatible namespaced extension point; extension naming and
ownership rules still need agreement. Existing contracts are checked against the Draft
2020-12 meta-schema by backend tests.
