# Engineering Agent · Review and save an Experiment Draft

Use **Experiments & Studio → Open live Registry → Draft with Engineering Agent**. Enter an objective, generate and inspect the conditions, parameter samples, metrics and run count. Reject returns to the Registry without saving. Revising the objective discards the preview. **Accept and save draft** creates a persistent Draft and opens its UUID in the live Studio. A refresh before acceptance loses the in-memory preview. The existing demo assistant remains separate.

Both routes require the same [development engineer](../architecture/f9-task-03-persistence.md#local-development-identity) as the [Experiment API](experiment-v1.md). There is no authentication or per-user authorization. Use locally only.

Older Compose images can lack LangGraph even when the Windows backend environment passes tests. If the backend reports a missing langgraph module, run `docker compose up -d --build --no-deps --wait backend` with the development database running. This installs the already declared backend dependencies. Confirm both routes appear in /openapi.json.

## Generate without saving

POST `/api/v1/engineering-agent/draft` accepts one nonblank objective.

```json
{"objective":"Compare emergency braking on wet roads at different speeds."}
```

HTTP 200 returns the following proposal. The server issues a proposalId and stores a review binding. No Experiment exists yet. Only the objective and the structured Draft are review content. The validation result describes deterministic agent checks. Passing v1 structure checks gives no safety assurance.

```json
{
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

The server reruns the offline graph from the reviewed objective, validates the result and compares the complete typed specification before creating from server output. A mismatch returns 409. Regenerate and review again. Only the canonical draft is compared, since each graph run creates a fresh mock receipt. No receipt, actor ID, source type or client validation claim is accepted in the body.

HTTP 201 returns a full [ExperimentResponse](experiment-v1.md) with Location pointing to GET /api/v1/experiments/{id}. Expect sourceType ai_drafted, status DRAFT, specificationVersion 1 and the configured creator. Subsequent Studio edits go through normal versioned PUT. The origin stays ai_drafted. Retry the exact request with the same proposalId after a lost response. HTTP 200 returns the same Experiment at its current revision and the same Location. A fresh preview issues a separate identity even for identical text.

| HTTP | Meaning |
| --- | --- |
| 422 | Request validation failed, acceptance missing or false, invalid agent output, failed agent validation, mismatched objective, incompatible scenarios or unknown parameter |
| 409 | proposal_changed during acceptance |
| 502 | generation_failed |
| 503 | Development identity or storage unavailable |

Request errors use the normal validation_error envelope. Agent failures return sanitized http_error details, for example:

```json
{"status":"http_error","detail":{"code":"unsupported_parameter","errors":["Unrecognized parameter name or unit."]}}
```

## Architecture and limits

The integration keeps the existing graph and tools intact. The offline planner uses wet-braking and generic templates with one scenario each. There is no LLM call. The independent mapper accepts several internal plans when they share one objective, ordered metric list and budget. It converts scenario fields to camelCase and maps speed_kmh and friction_coefficient to speedKmh and friction. Lists remain discrete values. No sampling method is inferred. Unsupported parameters fail explicitly. The mapper uses canonical v1 Pydantic validation and tests check the shared JSON Schema.

Apply migration f900061 before serving requests. Preview stores only proposal metadata, including the engineer and SHA-256 of the typed draft. First acceptance locks the proposal row and checks identity, content and a 30-minute lifetime before regenerating. Unknown, mismatched or expired pending proposals return 409. The Experiment, revision, scenarios, both audit events and proposal link commit together. Rejection dismisses the local preview. It does not revoke the ID on the server. Saving a draft grants no execution authority.
