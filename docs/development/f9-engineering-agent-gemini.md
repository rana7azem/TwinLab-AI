# F9 Engineering Agent planner selection

Apply Alembic revision `f900063` before enabling Gemini. This forward-only change
updates the PostgreSQL receipt guard in place. It leaves all previous rows intact.

## Server configuration

| Setting | Default | Behavior |
| --- | --- | --- |
| `F9_GEMINI_ENABLED` | `false` | Explicit opt-in to Gemini generation |
| `F9_GEMINI_MODEL` | `gemini-3.1-flash-lite` | Also accepts `gemini-3.5-flash-lite` |
| `GOOGLE_API_KEY` | Unset | Supply through backend secret configuration only |

Restart the backend after changing settings. Invalid model configuration fails
settings validation. The research setting `ENGINEERING_LLM_MODEL` does not control
F9. Keep historical model identifiers valid for replay when extending the allowlist
and update the database guard with a new migration.

## Preview and review

`POST /api/v1/engineering-agent/draft` accepts an objective and an optional planner.
Omission or `"deterministic"` uses the offline templates even when Gemini is enabled.
Only `"gemini"` sends the objective to Google. Review data-sharing permissions before
enabling external generation. Clients cannot supply a model, key or receipt metadata.

```json
{
  "objective": "Compare visibility distances of 20 m and 40 m over seven runs.",
  "planner": "gemini"
}
```

The preview adds `planner` and `model` alongside `proposalId`, `draft` and `validation`.
The model is null for deterministic proposals. Both planners use the existing
LangGraph validators and [parameter registry](engineering-agent-parameter-mapping.md).
Engineers must check semantic coverage of the objective, including constraints
that a model might omit. A proposal provides no evidence of simulator execution.

Disabled Gemini and missing credentials return 503. Provider failure returns 502
and provider timeout returns 504. The SDK timeout is 30 seconds with zero retries.
Invalid requests, structured drafts and unsupported parameters return 422.
Failed previews do not issue receipts or switch planners.

Send only `proposalId`, `accepted: true` and the exact reviewed `draft` to
`POST /api/v1/engineering-agent/draft/accept`. Acceptance uses the stored snapshot
even if Gemini has since been disabled. Ownership, expiry and digest checks remain
in force. First acceptance returns 201 and authorized replay returns 200.
