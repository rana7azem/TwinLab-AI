# Experiment v1 · Draft wire contract

[Canonical JSON Schema](../../contracts/api/v1/experiment.schema.json) · [Pydantic models](../../backend/app/api/v1/experiments.py) · [TypeScript](../../frontend/src/lib/experimentApi.ts) · [Shared examples](../../contracts/api/v1/fixtures/experiment)

Scope is Draft exchange. No HTTP operations or storage exist. This replaces the unpublished provisional Experiment shape before release. It follows Milestone 5 FR-06–16, FR-19–24 and Appendix B, ERD 02A and sequences 04A/B referenced in the [Task 01 audit](../architecture/f9-task-01-experiment-audit.md). Field spellings and request envelopes are API design choices.

## Which shape to validate

The schema root resolves to ExperimentResponse. For requests resolve the indicated JSON Pointer against the same root document, retaining its definitions. Never infer the operation from client fields.

| Schema fragment | Purpose | Required keys |
| --- | --- | --- |
| #/$defs/ExperimentDraft | Proposed manual create | specification |
| #/$defs/ReplaceExperimentDraft | Full replacement of editable content | specification, expectedSpecificationVersion |
| #/$defs/ExperimentResponse | Persisted Experiment, including one still in DRAFT | All response fields shown below |
| #/$defs/ScenarioDraft | Embedded input, no ID | name, parameterDefinition |

A minimal create request follows. The scenario array may be empty during drafting (02A).

```json
{"specification":{"objective":"Study stopping distance","scenarios":[]}}
```

A complete replacement request supplies the last observed positive version. A future service must reject stale writes. Missing optional fields in a replacement are removed.

```json
{
  "expectedSpecificationVersion":1,
  "specification":{
    "objective":"Compare braking on wet roads",
    "scenarioFamily":"emergency_braking",
    "scenarios":[{
      "name":"Wet braking","weather":"rain","roadSurface":"wet",
      "parameterDefinition":{"speedKmh":[30,50,70],"friction":{"min":0.3,"max":0.7}}
    }],
    "evaluationMetrics":["collision","stopping_distance","time_to_collision"],
    "executionPlan":{"runCount":9,"variationMethod":"grid"}
  }
}
```

Example response for the minimal create request:

```json
{
  "id":"b2cd82e1-cd9d-4a29-8082-b3efaf37c750",
  "createdBy":"30c95dc8-393f-4c47-b670-8ae932db0edf",
  "sourceType":"manual","sourceExperimentId":null,
  "status":"DRAFT","failureCategory":null,
  "createdAt":"2026-12-18T09:00:00Z","updatedAt":"2026-12-18T09:00:00Z",
  "specificationVersion":1,"schemaVersion":"schema:experiment@1",
  "specification":{"objective":"Study stopping distance","scenarios":[]}
}
```

## Specification fields

- Required objective contains non-whitespace text. Whitespace is preserved on the wire. Required scenarios contains zero or more ScenarioDraft values. Optional name and scenarioFamily are nonblank. Optional description allows empty text.
- A supplied scenario has a nonblank name. Optional environment, weather, roadSurface and trafficLevel are nonblank strings. Its required parameterDefinition maps one or more nonblank parameter names to either a closed numeric min/max pair or a nonempty list of numeric samples. speedKmh uses km/h and friction is a coefficient. The map is the only dynamic key space. Bounds ordering, recognized parameters, units, compatibility and sampling semantics require deterministic domain checks later.
- Optional evaluationMetrics is a nonempty list of nonblank metric names. Optional executionPlan requires a positive integer runCount, the planned budget independent of the number of samples. Optional variationMethod accepts random or grid. The prototype agent's 10,000-run cap is local to that agent.
- A persistent Scenario is a separately identified, experiment-owned record. Its [provisional schema](../../contracts/api/v1/scenario.schema.json) is outside this contract. Do not send persistent IDs, library IDs or mock IDs inside ScenarioDraft.
- The graph's internal ExperimentDraft needs a future reviewed conversion. Wrap its scenario in an array, map road_surface and traffic_level to camelCase, map parameter_ranges to parameterDefinition (speed_kmh → speedKmh, friction_coefficient → friction), preserve lists, map evaluation_metrics to evaluationMetrics and number_of_runs to executionPlan.runCount. Discard mock_scenario_id. UI title maps to name, targetRuns to runCount. Graph checks and UI flags cannot validate, persist or authorize a request.

## Server fields and lifecycle

id and createdBy are the resource and authenticated creator UUIDs. sourceType is manual, ai_drafted, red_team_candidate or follow_up. sourceExperimentId is a UUID for linked experiments and null for originals. failureCategory is nonblank text or null. Both nullable keys must be present. UUIDs use lowercase canonical hyphenated spelling. createdAt and updatedAt are UTC RFC 3339 strings with uppercase T and Z and optional fractional seconds. Future persistence must preserve creation time and prevent modification times preceding it.

| status | Meaning |
| --- | --- |
| DRAFT | Editable, possibly incomplete |
| VALIDATED | Passed deterministic schema and adapter checks |
| QUEUED | Authorized human approval recorded for the current specification |
| RUNNING | Execution in progress |
| EVALUATING | Run outcomes being assessed |
| ANALYZING | Results being analyzed |
| COMPLETED | Analysis finished |
| FAILED | Experiment process failed, distinct from an adverse run result |
| ARCHIVED | Retained after archival |

This vocabulary describes reads. Initial saves produce DRAFT. Status, identity, approval and timestamps are forbidden in writes. Schema acceptance alone cannot certify a lifecycle state. Configuration schemas for simulation, driving agent and execution path, extensions, validation evidence, decisions and transition enforcement remain outside this Draft slice. Until defined, these extra fields are rejected. No simulator readiness can be inferred.

## Validation and versioning

Use Draft 2020-12 **with format assertions enabled**, including calendar checking for date-time. Input JSON uses camelCase. Reject unknown properties, explicit null in drafts, numeric strings and boolean counts. Integral JSON numbers such as 1.0 satisfy integer semantics. Pydantic uses snake_case internally. Call model_validate_json and model_dump_json(by_alias=True) for wire exchange. Inspect ValidationError.errors() for field locations and error types. Existing HTTP error conventions are documented [here](frontend-backend.md). TypeScript checks shapes at compile time. Runtime UUIDs, times, map cardinality and numeric constraints still require validation.

- API v1 identifies the wire contract. Coordinate breaking changes with a new endpoint major and schema ID. Review optional additions with strict readers before rollout.
- schemaVersion identifies the specification definition, currently schema:experiment@1. A changed definition must have its own identifier.
- specificationVersion identifies a revision within one Experiment, starting at 1. A content change advances it and must invalidate prior validation and approval. The server checks expectedSpecificationVersion against the current revision. Exact change normalization remains open.
- A snapshot is the actual content for a revision. A revision number or digest cannot reconstruct it. Historical retention, duration, location, hashing and storage strategy remain undecided. No snapshot store is implied.

Regenerate types from the repository root with `python scripts/experiment_types.py`. Verify with `python scripts/experiment_types.py --check`. Run `python -m pytest tests/test_experiment_contract.py` from backend in its environment. Both validators consume the same fixture files. The filename prefix selects the operation and parent directory gives the expected outcome. Frontend lint and build type-check the generated file.
