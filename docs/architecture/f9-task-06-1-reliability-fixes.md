# F9 Task 06.1 — Engineering Agent regression report

## Regression cases

The original accept handler regenerated from caller-supplied text. Different objectives using the same template could pass comparison. Every successful call created a fresh Experiment. Substring matching also classified braking in a dry drivetrain as rainy.

Run the following from backend using the existing dedicated local test configuration. The fixture checks the connected database and migration head. Use only twinlab_test.

```powershell
$env:TWINLAB_POSTGRES_TESTS = '1'
$py = '.\.venv\Scripts\python.exe'
& $py -m alembic current
& $py -m alembic check
& $py -m pytest -p no:cacheprovider -v tests/test_engineering_agent_api.py
& $py -m pytest -p no:cacheprovider
```

| Regression | Reproduction and expected outcome |
| --- | --- |
| Duplicate acceptance | Submit the same accepted preview twice in sequence and in two synchronized requests. Expect one 201 and one 200, matching Location and resource ID, one revision and exactly two audit events. Retry after editing in Studio and expect the latest revision unchanged. |
| Modified review | Replace just the objective using another wet braking prompt or swap IDs across different drafts. Change the run count, forge an ID, switch actors or age a pending review past 30 minutes. Expect 409 and no Experiment. Missing proposalId or unexpected fields yield 422. |
| Weather | Brake on dry terrain, test braking in a drivetrain, train dynamics and wetlands. Expect clear weather. Wet-road braking, rainy-road brake tests and braking in rain still produce the wet template. |

## Persistence and scope

Migration `f900061` adds one table. The existing schema has no pre-Experiment review identity that workers can lock across restarts. Each successful preview stores a random database UUID, engineer FK, creation time and SHA-256 digest of the entire typed v1 draft including the objective. The digest uses sorted compact JSON with wire aliases, ASCII escapes and finite numbers. Equivalent typed JSON normalizes before comparison. The canonical Experiment schema is unchanged.

The acceptance transaction locks that row, checks the engineer and digest, and returns the linked Experiment on replay. First acceptance checks expiry and regenerates the plan before creating the Experiment. The unique Experiment FK, initial snapshot, scenarios and both audit events commit atomically. Rollback leaves a pending review retryable. The local graph runs under the row lock on first acceptance. Reassess this before adding network calls.

Each distinct preview is independently acceptable, even for the same objective. UI rejection discards the local preview. A retained pending ID remains usable by the same actor until expiry. Thirty minutes is a pilot default. There is no cleanup policy or automatic downgrade. Retain accepted links for retry safety. This mechanism cannot establish human intent or authenticate individuals sharing a development identity. Classification still uses templates and cannot infer negation or validate physics. No simulation authorization is granted.

See the [API examples](../api/engineering-agent.md). The original Task 06 guide describes pre-fix behavior. Include proposalId from the preview in all acceptance requests and use the new head.

## Verification

Frontend tests passed 12/12. TypeScript, npm lint (tsc), production build, Ruff and Pyright passed. Migration applied to twinlab_test and Alembic reported no new upgrade operations.
