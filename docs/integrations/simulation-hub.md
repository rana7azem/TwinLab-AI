# Simulation Hub integration boundary

## Purpose and scope

The Simulation Hub is a future modular-monolith boundary between TwinLab run management and
one or more simulator adapters. It is not implemented in F9. These contracts describe logical
messages, not deployed services, endpoints, or a selected transport.

CARLA, ROS 2-based systems, Siemens Innexis VSI, and Siemens Simcenter Amesim must be integrated
through adapters. Core experiment, scenario, and run modules must not import simulator SDKs or
assume simulator software, licenses, or Siemens-hosted infrastructure are installed locally.

## Logical exchange

1. TwinLab validates an approved run request and asks the Hub to dispatch it.
2. The Hub selects an adapter using capabilities and operational policy kept outside the
   simulator-neutral submission payload.
3. The Hub sends a versioned `submission.schema.json` message. Its `requestId` is the
   idempotency and correlation key; `runId` and `scenarioId` identify the requested work.
4. An adapter translates the neutral configuration into simulator-specific inputs and runs
   the simulator in its own supported environment.
5. The adapter reports accepted, started, progress, telemetry, completed, failed, or cancelled
   events using `event.schema.json`. Telemetry payloads follow
   `contracts/api/v1/telemetry-batch.schema.json`.
6. The Hub validates and correlates events, then hands normalized status and telemetry back
   to run/telemetry modules. The Hub does not own experiment evaluation policy.

Future adapter capabilities should identify supported contract versions and operational
limits without exposing vendor details as core-domain fields. Retries must preserve
`requestId`; duplicate event handling, ordering, cancellation guarantees, and timeout policy
still need explicit decisions.

## Remote deployment and communication

Adapters may be co-located with TwinLab or deployed remotely near simulator installations.
The eventual connection must use authenticated, encrypted communication, correlate every
message to a run, and keep credentials out of contract payloads and logs. A remote deployment
may initiate an outbound connection where site firewalls prohibit inbound access.

The transport (HTTP, message broker, streaming connection, or another option), identity
provider, credential rotation, network topology, artifact transfer, and retry semantics are
deferred. No specific transport or vendor integration is implied by these JSON Schemas.

## Boundary and safety requirements for future work

- Keep vendor SDKs and licensing logic in adapter packages, not core modules.
- Validate contract versions and payloads at the Hub boundary.
- Treat adapter messages and artifacts as untrusted input.
- Preserve run correlation, timestamps, sequence information, and failure details.
- Apply authorization, resource limits, audit logging, and cancellation policy before
  enabling remote execution.
- Keep simulator deployments and secrets outside local F9 Compose and GitHub CI.

## Current status

The schemas under `contracts/simulation/v1/` are provisional envelopes only. No adapter,
execution endpoint, queue, telemetry ingestion pipeline, simulator process, or remote
connectivity has been implemented.
