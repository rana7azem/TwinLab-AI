# Known risks and deferred decisions

This list records known limitations of the F9 foundation. It is not a security certification
or a finalized product requirements document.

## Known risks

- **Provisional domain contracts:** Experiment, Scenario, Run, and Telemetry fields and
  lifecycle states have not been approved as final business requirements.
- **Known frontend dependency advisories:** The Stage 3 npm audit recorded two moderate
  React Router findings. A forced major-version upgrade was intentionally deferred; review
  current advisories and compatible fixes before production use.
- **No application identity model:** Authentication, authorization, tenancy, audit ownership,
  and API access policy are not implemented.
- **Development-only Compose setup:** Default credentials and exposed local ports are for
  development. Compose is not a hardened production deployment.
- **No simulator controls:** Adapter trust, remote authentication, secrets rotation,
  sandboxing, resource limits, cancellation guarantees, retries, and artifact validation are
  not implemented.
- **Telemetry scale and semantics:** Signal catalogs, units, sampling frequency, ordering,
  retention, storage, and data-quality rules remain open.

## Deferred decisions

- Final Experiment/Scenario/Run domain model, ownership and relationship rules.
- Approved lifecycle states, transition permissions, and evaluation behavior.
- API authentication, authorization, pagination, idempotency, and general error conventions.
- Canonical contract and schema hosting domain; current `$id` values are stable identifiers.
- Extension naming, ownership, validation, and deprecation policy.
- Simulation Hub transport, adapter capability negotiation, identity provider, deployment
  topology, retry/ordering behavior, timeout policy, and artifact exchange.
- Telemetry persistence strategy, retention, privacy, and performance targets.
- Production hosting, observability, backup, recovery, and operational SLOs.

These decisions should be made before the related production or F10 functionality is
implemented. The F9 contracts must not be interpreted as approval of the deferred choices.
