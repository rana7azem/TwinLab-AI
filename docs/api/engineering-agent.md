# Engineering Agent · Review and save an Experiment Draft

Open `/assistant` or **Draft with Engineering Agent** at `/experiments?mode=live`.
Both use the same service. Editing the objective or planner clears the review.
Rejecting dismisses the local preview without revoking its server ID. A refresh loses
an unaccepted preview. **Accept and save draft** opens the persisted Studio UUID.

Both POST routes require the same [development engineer](../architecture/f9-task-03-persistence.md#local-development-identity) as the [Experiment API](experiment-v1.md). There is no authentication or per-user authorization. Use locally only.

Older Compose images can lack LangGraph even when the Windows backend environment passes tests. If the backend reports a missing langgraph module, run `docker compose up -d --build --no-deps --wait backend` with the development database running. This installs the already declared backend dependencies. Confirm all three routes appear in /openapi.json.

## Configuration and preview

GET `/api/v1/engineering-agent/capabilities` returns `gemini` (one of `available`,
`disabled`, `credentials_missing`) and the server's `model` identifier without a
database session, credential disclosure or provider probe. See [server settings](../development/f9-engineering-agent-gemini.md).

POST `/api/v1/engineering-agent/draft` accepts a nonblank objective and optional
`planner`. Omission or `"deterministic"` uses templates. Explicit `"gemini"` requires
server enablement and sends the objective to Google. Client model overrides and
unknown fields fail validation. The following example uses the baseline.

```json
{"objective":"Compare emergency braking on wet roads at different speeds."}
```

HTTP 200 returns the following proposal. The server issues a proposalId and stores a review binding. No Experiment exists yet. Only the objective and the structured Draft are review content. The validation result describes deterministic agent checks. Passing v1 structure checks gives no safety assurance.

```json
{
  "planner": "deterministic",
  "model": null,
  "proposalId": "b414e8a0-944a-49be-b89b-2664f803efb3",
  "draft": {
    "specification": {
      "objective": "Compare emergency braking on wet roads at different speeds.",
      "scenarios": [{
        "name": "Emergency braking on a wet road",
        "environment": "road",
        "weather": "rain",
        "roadSurface": "wet",
        "trafficLevel": "low",
        "parameterDefinition": {
          "speedKmh": [30, 50, 70],
          "friction": [0.3, 0.5, 0.7]
        }
      }],
      "evaluationMetrics": ["collision", "stopping_distance", "time_to_collision"],
      "executionPlan": {"runCount": 9}
    }
  },
  "validation": {"valid": true, "errors": []}
}
```

## Accept after review

POST `/api/v1/engineering-agent/draft/accept` requires the returned proposalId, JSON boolean true and the exact reviewed draft. For example, after a human selects the save action, send this body using the parsed preview response:

```js
JSON.stringify({ accepted: true, proposalId: preview.proposalId, draft: preview.draft })
```

The server locks the receipt and checks the configured engineer, submitted typed draft
digest and stored evidence. First acceptance requires a matching immutable snapshot and
an age under 30 minutes. It creates the Experiment from the stored snapshot without
planning again, even when the provider is unavailable. Actor, model and validation
claims cannot be supplied by the client. Unknown IDs, conflicts and expired pending
reviews return 409. Request a fresh preview in those cases.

HTTP 201 returns a full [ExperimentResponse](experiment-v1.md) with Location pointing to GET /api/v1/experiments/{id}. Expect sourceType ai_drafted, status DRAFT, specificationVersion 1 and the configured creator. Subsequent Studio edits go through normal versioned PUT. The origin stays ai_drafted. Retry the exact request with the same proposalId after a lost response. HTTP 200 returns the same Experiment at its current revision and the same Location. A fresh preview issues a separate identity even for identical text.

| HTTP | Meaning |
| --- | --- |
| 422 | Request validation failed, acceptance missing or false, invalid agent output, failed agent validation, mismatched objective, incompatible scenarios or unknown parameter |
| 409 | proposal_changed during acceptance |
| 502 | generation_failed |
| 503 | Development identity or storage unavailable, gemini_disabled or gemini_credentials_missing |
| 504 | generation_timeout |

Request errors use the normal validation_error envelope. Agent failures return sanitized http_error details, for example:

```json
{"status":"http_error","detail":{"code":"unsupported_parameter","errors":["Unknown or ambiguous parameter. Use a registered name with explicit units."]}}
```

## Architecture and limits

Apply through `f900063`. The graph checks the objective, plans a scenario, validates
the structured output and prepares an in-memory mock identifier. Only canonical
Experiment v1 content enters the draft. The [12-parameter registry](../development/engineering-agent-parameter-mapping.md)
preserves samples and the independently proposed run count.

The preview transaction records the actor, creation time, canonical JSON snapshot,
SHA-256 digest and server-selected planner and model. The identity transaction closes
before planner execution. Registration starts only after successful mapping. A failure
during acceptance rolls back the Experiment, revision, scenarios, audit events and
receipt link together. A pre-snapshot pending receipt requires fresh review. A linked
legacy receipt still permits an actor- and digest-verified replay. Saving never grants
execution authority.
