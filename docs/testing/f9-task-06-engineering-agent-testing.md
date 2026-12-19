# F9 Engineering Agent verification guide

Use the [handover](../engineering-agent-handover.md) for startup, test commands and
the evidence ledger. This guide covers the integrated flow at `085cc3e`. The original
Task 06 WIP checklist is available with
`git show cb4a940:docs/testing/f9-task-06-engineering-agent-testing.md`.
Its request bodies and expected defects predate the snapshot protocol.

## Test boundaries

* Use synthetic objectives. Keep screenshots, request bodies, actor IDs, database
  connection details and logs private. Record test counts and skip reasons separately.
* The [dedicated PostgreSQL procedure](../architecture/postgres-local-development.md#test-migrations-and-execution)
  requires `TWINLAB_POSTGRES_TESTS=1`, verified `twinlab_test` and head `f900063`.
  Some tests commit unique records. Never target development or reset shared storage.
* Frontend service tests mock fetch. `npm run test:assistant` uses the production build
  and intercepted traffic in Edge at 1440 and 390 pixels. Its successful refresh
  demonstrates a GET by UUID against a fixture. Use PostgreSQL tests for actual storage.
* The backend Gemini tests mock the provider. Do not run benchmarks or submit a live
  Gemini objective as part of regression. Capabilities checks are provider-free.

## Browser matrix

| Case | Expected evidence |
| --- | --- |
| Enter `/assistant` and `/experiments?mode=live&draft=agent` | Same F9 planners and review controls. Demo context stays isolated. |
| Deterministic wet braking (W) | Rain, wet road, low traffic, speedKmh [30,50,70], friction [0.3,0.5,0.7], nine proposed runs. |
| Generic baseline (G), including dry drivetrain braking | Clear dry template, three proposed runs. Inspect whether it meets the actual engineering need. |
| Disabled, missing or unreachable configuration | Gemini unavailable. Baseline remains selectable. |
| Explicit Gemini with mock provider | Only objective and planner sent. Compare returned model, conditions, units, ordered samples, metrics and budget. |
| Cancel, edit objective or switch planners | Review cleared. No resubmission on cancel. Ignore stale success and failure. |
| Reject | No acceptance request. Refresh loses the preview. The server receipt remains pending until expiry. |
| Save fails ambiguously | Retry the same proposalId and draft. No new generation. |
| Accept, refresh and edit | Studio opens the returned UUID. Revision 1 is ai_drafted. Save at expectedSpecificationVersion 1 creates revision 2. A stale edit returns 409. |
| Check demo isolation | Demo tools stay mocked. No invented tool calls, simulation results or safety assurance in live review. |

## API and persistence matrix

Follow the [wire examples](../api/engineering-agent.md). For a deterministic generation request
use `{"objective":"Compare braking on wet roads"}`. Always retain the actual
`proposalId` and the complete returned `draft`. Do not edit the only copy for negative tests.

| Suite in backend/tests | Assertions |
| --- | --- |
| test_engineering_agent_api.py | Missing consent, extra fields or malformed input → 422. Changed typed content, wrong actor, unknown ID or expired pending receipt → 409. Sequential and concurrent acceptance yield one 201 and one 200 with the same resource. Late audit failure rolls back. |
| test_proposal_snapshot.py | Snapshot and digest checks, immutable guard, deterministic receipt upgrade, bound legacy replay and refusal of pending legacy receipts. |
| test_f9_gemini.py | Provider-free capabilities, no client model override, one generation, no open transaction during generation, canonical name handling, sanitized errors and acceptance after disabling Gemini. |
| test_parameter_mapping.py | All supported aliases, units, collision detection, invalid samples, canonical round trip, independent budget and persisted snapshot. |
| test_engineering_llm.py | Research planner compatibility and failure propagation. |

Preview writes a receipt only. Invalid generation must leave no receipt.
Check the linked receipt on the test database after a successful save using
`SELECT planner, model_name, draft_snapshot IS NOT NULL AS snapshot_present, octet_length(draft_digest) AS digest_bytes FROM agent_proposal WHERE experiment_id=:'eid'::uuid;`
after setting eid below. Expect a snapshot and 32 digest bytes for new proposals.
Replay after Studio edits returns the current revision without a new audit event.
Different preview IDs for identical objectives are independent reviews.

## Read-only PostgreSQL verification

From another PowerShell window at the repository root, open the existing **test** database with session-level read-only enforcement. Use the configured DB role if customized. For a separately authorized inspection of existing development records only, use `-d twinlab` and the same read-only option. Never run the test suite on development. The commands below assume the Compose database service is named db.

```powershell
docker compose exec -e PGOPTIONS="-c default_transaction_read_only=on" db psql -X -U twinlab -d twinlab_test -v ON_ERROR_STOP=1
```

At the psql prompt, paste these statements in groups. Paste the exact trimmed test objective and UUIDs **without quotes** when prompted. Q0 works before a UUID exists. Replace the objective via the prompt for separate browser and API runs. Keep the same actor throughout the comparison. Avoid concurrent tests under that actor.

```sql
SELECT current_database(), current_user, current_setting('transaction_read_only');
-- Require twinlab_test and on.
\prompt 'Test actor UUID: ' actor
\prompt 'Exact objective: ' objective
-- Q0: compare before preview, after rejection/failure and after one acceptance.
SELECT count(*) AS matching_initial_drafts
FROM experiment e
JOIN experiment_specification_version v ON v.experiment_id=e.experiment_id
WHERE e.created_by=:'actor'::uuid AND v.specification_version=1
  AND v.specification->>'objective'=:'objective';

SELECT
  (SELECT count(*) FROM experiment WHERE created_by=:'actor'::uuid) AS experiments,
  (SELECT count(*) FROM experiment_specification_version WHERE actor_id=:'actor'::uuid) AS revisions,
  (SELECT count(*) FROM audit_event WHERE actor_id=:'actor'::uuid) AS events,
  (SELECT count(*) FROM scenario s JOIN experiment e USING (experiment_id)
   WHERE e.created_by=:'actor'::uuid) AS scenarios;
```

One wet-braking acceptance in isolation should change the four actor totals by +1, +1, +2 and +1. A rejected, failed or preview-only request should change none. Use the returned UUID for the rest.

```sql
\prompt 'Saved Experiment UUID: ' eid
-- Q1: current resource, source and responsible actors.
SELECT e.experiment_id, e.source_type, e.status, e.source_experiment_id,
       e.created_by, u.user_id, v.actor_id, e.specification_version, v.schema_version,
       e.created_at, e.updated_at, e.created_by=:'actor'::uuid AS expected_creator,
       v.actor_id=:'actor'::uuid AS expected_author
FROM experiment e JOIN app_user u ON u.user_id=e.created_by
JOIN experiment_specification_version v USING (experiment_id,specification_version)
WHERE e.experiment_id=:'eid'::uuid;

-- Q2: save the initial hash and content before editing, then repeat and compare.
SELECT specification_version, actor_id, created_at, schema_version,
       specification_definition_hash,
       specification_definition_hash =
         encode(sha256(convert_to(f9_canonical(specification),'UTF8')),'hex') AS digest_matches,
       jsonb_pretty(specification) AS stored_specification
FROM experiment_specification_version
WHERE experiment_id=:'eid'::uuid ORDER BY specification_version;

-- Inspect the protection itself without attempting a mutation.
SELECT tgrelid::regclass AS relation, tgname, tgenabled, pg_get_triggerdef(oid)
FROM pg_trigger
WHERE NOT tgisinternal AND tgname='immutable_history'
  AND tgrelid IN ('experiment_specification_version'::regclass,
                  'scenario'::regclass,'audit_event'::regclass);

-- Q3: event details and multiplicity. Timestamps can tie within one transaction.
SELECT specification_version, event_type, actor_type, actor_id, occurred_at,
       event_details, count(*) OVER (PARTITION BY specification_version,event_type) AS copies
FROM audit_event WHERE experiment_id=:'eid'::uuid
ORDER BY specification_version, occurred_at, event_id;

-- Q4: owned persistent scenario references and their actual snapshot contents.
SELECT s.scenario_id, s.specification_version, s.position,
       v.specification->'scenarios'->s.position AS scenario_content,
       (v.specification->'scenarios'->s.position) ?| ARRAY['id','mock_scenario_id','mockScenarioId']
         AS contains_disallowed_id
FROM scenario s JOIN experiment_specification_version v
USING (experiment_id,specification_version)
WHERE s.experiment_id=:'eid'::uuid ORDER BY s.specification_version,s.position;

-- Q5: group distinct resources by first snapshot, even if a later edit changed one.
SELECT e.created_by, v.specification_definition_hash,
       count(DISTINCT e.experiment_id) AS resources,
       array_agg(e.experiment_id ORDER BY e.created_at) AS ids
FROM experiment e JOIN experiment_specification_version v USING (experiment_id)
WHERE e.created_by=:'actor'::uuid AND e.source_type='ai_drafted'
  AND v.specification_version=1 AND v.specification->>'objective'=:'objective'
GROUP BY e.created_by,v.specification_definition_hash
HAVING count(DISTINCT e.experiment_id)>1;
```

Q1 should show expected_creator and expected_author true for this single-engineer run. Q2 must show contiguous versions with matching hashes and unchanged historical content. Enabled ordinary triggers show `O`. This inspection is evidence of configured protection, not a test of every privileged bypass. Q3 at version 1 must show one SPECIFICATION_RECORDED with hash and one AI_DRAFT_ACCEPTED with generator engineering_agent and sourceType ai_drafted. Both actors are users. Version 2 has only its new recording event. Q4 starts at position 0 with a generated UUID and false for disallowed IDs. Q5 is normally empty before replay. Matching content can also result from intentional independent experiments. Correlate with the request log. Exit psql with `\q`.

## Engineering quality assessment

Score the **proposal before saving**, independently from technical pass/fail. For each dimension give 0 for missing or contradictory, 1 for partially useful with explicit caveats, 2 for a justified match. This is a review aid, not a product requirement, numerical safety threshold or certification.

| Dimension | Evidence to record |
|---|---|
| Relevance | Quote the requested phenomenon, conditions and constraints. Underline contradictions such as wet steering becoming dry braking. |
| Completeness | Inventory requested versus proposed scenarios, units, environmental conditions, metrics, run budget and missing inputs. Do not infer unreported settings. |
| Parameter choice | Are speed and friction relevant? Are requested values present? Distinguish individual samples from bounds, distributions and sampled combinations. |
| Engineering plausibility | Ask a domain reviewer to justify assumptions using the applicable vehicle, road, data and simulator constraints. Unknown friction provenance, units or operating limits need review. The Agent has no physical model. |
| Objective–metric alignment | Can the metrics answer the question? Stopping distance addresses braking. Collision and stopping distance alone do not measure yaw response. |
| Scenario quality | Compare name, weather, road surface, environment, traffic and requested variations. Note ignored requirements and generic substitutions. |
| Repeatability | Compare W → G → W outputs semantically. Ignore mock receipts and server-generated resource metadata. Repeatable poor output remains poor. |
| Error reporting | Require an actionable reason, retained objective where supported, no raw exceptions and no false success state. |

For each case record `ID, revision/commit, input marker, observed output, HTTP result, database deltas, quality scores, evidence, verdict, issue owner`. Use Pass / Fail / Blocked / Not run for the functional test and a separate engineering decision (suitable for further review / revise / reject). Never average away an unsafe condition.
