# F9 Task 06 · Engineering Agent verification guide

## 1. Scope and evidence

Use this guide to decide whether an engineer can **generate, inspect, reject or accept a persistent Draft**. Acceptance means permission to save one proposal. It conveys no permission to simulate, queue or execute it.

Audit baseline: branch `feature/f9-task-06-engineering-agent`, HEAD `39b5e9c` plus the uncommitted Task 06 files. A checkout of that commit alone contains Task 05. Record both `git status -sb` and `git rev-parse --short HEAD` with every run. No application changes are needed.

**What was verified during this documentation pass**

- With PostgreSQL tests disabled, backend pytest reported **87 passed, 30 skipped**. Ruff passed. The Node suite reported **12 passed**, including five Agent service tests. The frontend tests mock HTTP. They do not mount React or prove browser persistence.
- Direct local graph probes preserved a 4,096-character objective, returned the generic template for “Measure yaw response on a dry road.” and returned **rain** for “Test braking in a dry drivetrain.” The last result is a relevance defect.
- A separate in-process FastAPI TestClient probe replaced the experiment service with a recording stub. Real generation and mapping returned 200 and passed the Draft JSON Schema. Empty scenarios, missing metrics and a changed positive budget returned 409. Zero runs returned 422. A same-template objective edit and two identical accepts each reached the stub and returned simulated 201 responses. This establishes a verification gap, not actual duplicate database rows.
- No browser session, live API write, PostgreSQL integration suite, build, Pyright or Alembic check was run for this documentation pass. The remaining procedures below are **expected results and verification instructions**. Do not mark them passed from a previous report.

### Implementation inspected

| Evidence | What to expect |
| --- | --- |
| [Graph](../../backend/app/modules/agents/engineering_agent/graph.py), [schemas](../../backend/app/modules/agents/engineering_agent/schemas.py), [tools](../../backend/app/modules/agents/engineering_agent/tools.py) | understand_request → plan_experiment → validate_plan → prepare_mock_scenario → END. Offline templates, no external LLM. The tool receipt carries a temporary UUID. There is no simulation edge. |
| [Proposal mapping](../../backend/app/modules/agents/engineering_agent/proposals.py), [HTTP routes](../../backend/app/api/v1/endpoints/engineering_agent.py) | One plan per graph call. map_plans can combine compatible plans. Preview resolves the engineer, validates agent output and maps it through Pydantic. Acceptance regenerates from the submitted objective and compares typed Drafts. |
| [Canonical schema](../../contracts/api/v1/experiment.schema.json), [wire models](../../backend/app/api/v1/experiments.py), [Agent API](../api/engineering-agent.md), [Experiment API](../api/experiment-v1.md) | JSON Schema root is the saved resource. The preview uses the ExperimentDraft definition inside an envelope. Runtime checks use Pydantic. Independent tests exercise JSON Schema. |
| [Service](../../backend/app/modules/experiments/service.py), [models](../../backend/app/modules/experiments/models.py), [migration](../../backend/migrations/versions/f90003_experiment_foundation.py) | The configured engineer owns creation and authors revision 1. PostgreSQL publishes the revision and records SPECIFICATION_RECORDED. The service adds AI_DRAFT_ACCEPTED in that transaction. |
| [Review](../../frontend/src/features/experiments/components/AgentReview.tsx), [request state](../../frontend/src/features/experiments/services/agentDraft.ts), [Registry](../../frontend/src/features/experiments/components/LiveExperiments.tsx), [Studio](../../frontend/src/features/experiments/components/LiveStudio.tsx) | In-memory proposal, explicit acceptance, then navigation to the persisted UUID. Registry and Studio show AI drafted. Rejection navigates away. |
| [Backend tests](../../backend/tests/test_engineering_agent_api.py), [frontend tests](../../frontend/tests/agentDraft.test.mjs) | Cover contract mapping, ownership, validation errors and service transitions. Rejection navigation, replay, actual reload and late transaction failures require separate evidence. |

## 2. Environment and safety

Use PowerShell. Start each shell at the repository root. Use synthetic objectives only. Development database `twinlab` is **inspection only**. All interactive Agent requests below, including previews, use a separate API explicitly connected to `twinlab_test`. Only run save cases if retaining test rows is acceptable. Do not change `.env`, expose secrets, run cleanup, change migration state or point these commands at production.

### 2.1 Check the regular stack without writing records

```powershell
Set-Location D:\Grad_Proj\TwinLab-AI
git status -sb
git rev-parse --short HEAD
docker compose config --quiet
docker compose up -d
docker compose ps
Invoke-RestMethod http://localhost:8000/api/v1/health
Invoke-RestMethod http://localhost:8000/api/v1/health/ready
(Invoke-WebRequest -UseBasicParsing http://localhost:5173/).StatusCode
(Invoke-RestMethod http://localhost:8000/openapi.json).paths.PSObject.Properties.Name
Invoke-RestMethod 'http://localhost:8000/api/v1/experiments?limit=1&offset=0'
```

Expect running frontend, healthy backend and db, health `ok`, readiness `ready`, frontend 200, both Agent routes and a 200 array (possibly empty). A healthy backend alone does not prove identity resolution. Inspect [the development Registry](http://localhost:5173/experiments?mode=live) or [Swagger](http://localhost:8000/docs) without submitting. Do not click save or use a write operation there. If the backend image lacks LangGraph, follow the existing [image instructions](../api/engineering-agent.md) in an authorized local environment. For 503 check [development identity](../architecture/f9-task-03-persistence.md#local-development-identity). Stop if the environment, database or identity is unexpected.

### 2.2 Dedicated backend · shell A

Prerequisites: Docker PostgreSQL 17 on `127.0.0.1:55432`, existing migrated `twinlab_test` at `f90003`, a backend Python 3.12 environment and an existing test actor. Compose internally uses `db:5432`. Windows port 5432 can reach a different cluster. See [local database guide](../architecture/postgres-local-development.md). No schema upgrade is part of this guide.

```powershell
Set-Location D:\Grad_Proj\TwinLab-AI\backend
$py = '.\.venv\Scripts\python.exe'
& $py --version
$env:TWINLAB_POSTGRES_TESTS = '1'
$env:BACKEND_CORS_ORIGINS = 'http://127.0.0.1:5196'
$guard = @'
from app.core.config import get_settings
from app.core.database import get_engine, verify_test_database
from sqlalchemy import text
e = get_engine()
if get_settings().app_env != "development" or e.url.host != "127.0.0.1" or e.url.port != 55432:
    raise SystemExit("Unexpected environment or server")
with e.connect() as c:
    verify_test_database(c)
    print(c.scalar(text("SELECT current_database()")))
    if c.scalars(text("SELECT version_num FROM alembic_version")).all() != ["f90003"]:
        raise SystemExit("Unexpected migration head")
'@
$guard | & $py -
if ($LASTEXITCODE -ne 0) { throw 'Stop. Verify local test configuration.' }
```

Expect exactly `twinlab_test`. If an explicit DATABASE_URL selects another database the guard should fail. Never override a failed guard. The shared pytest fixture creates unique `api-test:` users. If none exist, run the guarded Agent API tests in section 7 in another shell first. These add test records. Otherwise stop and ask the test environment owner.

```powershell
$actor = @'
from app.core.database import get_engine, verify_test_database
from sqlalchemy import text
with get_engine().connect() as c:
    verify_test_database(c)
    uid = c.scalar(text("SELECT user_id FROM app_user WHERE identity_key LIKE 'api-test:%' ORDER BY created_at DESC LIMIT 1"))
    if uid is None:
        raise SystemExit("No test engineer")
    print(uid)
'@ | & $py -
if ($LASTEXITCODE -ne 0 -or !$actor) { throw 'Test engineer unavailable' }
$env:DEVELOPMENT_ENGINEER_ID = ([guid]$actor).ToString()
$env:DEVELOPMENT_ENGINEER_ID
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8206
```

Record the test engineer UUID. This is a process-local selection. Keep shell A running. Stop if binding fails, including if another service owns 8206. Do not reuse an unknown listener.

### 2.3 Dedicated frontend · shell B

```powershell
Set-Location D:\Grad_Proj\TwinLab-AI\frontend
node --version
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8206/api/v1'
$env:VITE_USE_MOCK_DATA = 'false'
.\node_modules\.bin\vite.cmd --host 127.0.0.1 --port 5196 --strictPort
```

Use Node 24 with existing installed dependencies. Keep B running. Open a fresh browser profile, DevTools → Network → Fetch/XHR, enable Preserve log. Use [isolated live Registry](http://127.0.0.1:5196/experiments?mode=live). Verify the list request goes to **127.0.0.1:8206**, never 8000. Expect `GET /api/v1/experiments?limit=11&offset=0` for ten rows plus lookahead. If Vite reports a different origin, stop before submitting. The test API documentation is at http://127.0.0.1:8206/docs.

### 2.4 Run marker and baseline · shell C

```powershell
Set-Location D:\Grad_Proj\TwinLab-AI
$api = 'http://127.0.0.1:8206/api/v1'
$agent = "$api/engineering-agent/draft"
$tag = 'F906-' + [guid]::NewGuid().ToString('N').Substring(0,10)
$wet = "Compare emergency braking on wet roads at different speeds. $tag"
$dry = "Measure yaw response on a dry road. $tag"
$wet
$dry
Invoke-RestMethod "$api/health/ready"
(Invoke-WebRequest -UseBasicParsing "$api/experiments?limit=1").StatusCode
(Invoke-WebRequest -UseBasicParsing http://127.0.0.1:5196/).StatusCode
```

Expect ready, 200 and 200. Copy the exact printed objective strings. Use a fresh marker per independent run. Run Q0 in section 6 before testing. Use a separate marker for API acceptance so manual counts stay unambiguous. Close these dedicated shells after testing to discard process-only configuration. Stop only your own test servers with Ctrl+C.

## 3. Browser walkthrough

1. On the isolated route, check **Experiments Registry**, the live indicator and the 200 list response. From demo mode the button is **Open live Registry**. Do not use the header's Engineering AI drawer or the separate Assistant page for this workflow.
2. Click **Draft with Engineering Agent**. Expect `?mode=live&draft=agent` on page one. **Engineering objective** starts empty. **Generate proposal** is disabled until the input contains non-whitespace text.
3. Paste `$wet` and click **Generate proposal** once. Expect the generating message, disabled input and a single POST to `/engineering-agent/draft`. Use Network throttling if the state is brief. Inspect the 200 response using the W reference below. Q0 should remain zero for a fresh marker.
4. Review **Proposed objective**, planned runs, evaluation metrics, scenario name, Environment, Weather, Road surface, Traffic and Parameter samples. Verify the warning “Engineering safety has not been assessed.” In Network verify `validation.valid=true` and `validation.errors=[]`. The preview is read-only. **Revise objective** returns to input. It does not open Studio.
5. Click **Reject proposal**. Expect the Registry, no accept POST, no new row after reload and no Q0 change. Repeat generation with the same objective.
6. After reviewing again, click **Accept and save draft** once. This single action both accepts and saves. Expect **Saving…**, disabled actions, one POST to `/engineering-agent/draft/accept`, HTTP 201 and a Location header. There is no second approval or launch action.
7. Record the response `id`, `createdBy`, `sourceType`, `status`, `specificationVersion` and `specification`. Studio opens automatically on `http://127.0.0.1:5196/experiments?mode=live&draft=<UUID>` and issues a detail GET. Expect **AI drafted**, the same UUID and **Revision 1**. Run Q0–Q4 before editing.
8. Reload Studio with Ctrl+R. Confirm the same UUID, objective, parameters, metrics and count from a 200 GET. Click **Registry**, reload, find the unique marker and click the row marked **AI drafted** and **Draft**. The generated title may be blank, so the Registry initially uses the objective. Use **Next** if necessary.
9. Change **Title** to `F906 reviewed` and click **Save changes**. Expect PUT with `expectedSpecificationVersion:1`, then **Saved revision 2**. Reload and compare Q1–Q4. The original snapshot stays intact. Unsaved form changes and unaccepted previews are not durable.

### Exact output references

| Field | W · wet braking | G · generic, including dry-road requests |
|---|---|---|
| Rule after trimming and lowercasing | Contains `brak` AND either `wet` or `rain` as substrings | All other valid objectives |
| Objective | Original case, outer whitespace removed | Same |
| Scenario count and name | 1, Emergency braking on a wet road | 1, Initial engineering scenario |
| environment / weather / roadSurface / trafficLevel | road / rain / wet / low | road / clear / dry / low |
| parameterDefinition | `{"speedKmh":[30,50,70],"friction":[0.3,0.5,0.7]}` | `{"speedKmh":[30,50,70]}` |
| evaluationMetrics in order | collision, stopping_distance, time_to_collision | collision, stopping_distance |
| executionPlan | `{"runCount":9}` | `{"runCount":3}` |

The wire path starts at `draft.specification` on preview and `specification` on a saved resource. Compare JSON values, ignoring object order and 30 versus 30.0. Numbers are discrete samples. Neither template proposes continuous bounds, a variation method, an actual run schedule or a physical safety conclusion. Nine is the proposed budget, not evidence that a Cartesian sweep ran.

## 4. Manual test matrix

**How to run a row.** R = isolated Registry with section 2 checks complete. P = R plus a fresh W preview. S = saved W resource at revision 1. H = shell C with section 5 helpers, fresh W payload and Q0 baseline. T = guarded test environment in section 7. Generate = walkthrough steps 2–4. Save = step 6, only after review. Reload = Ctrl+R. For independent S rows create a fresh specimen. Q numbers refer to section 6. Capture the HTTP code, UUID, revision and query deltas. Severity is the impact of failing the check. A documented risk can reproduce current behavior and still fail a release criterion.

### A–B. Browser behavior and engineering content

| Test ID | Test name | Objective | Preconditions | Input | Steps | Expected result | Verification | Severity |
|---|---|---|---|---|---|---|---|---|
| A01 | Wet braking | Recognize the wet branch | R | `$wet` | Generate and expand the response | W with exactly one named scenario | Compare every W field and Q0 | High |
| A02 | Dry handling | Detect template mismatch | R | `$dry` | Generate and read metrics | G, no yaw metric. Flag relevance gap | Check roadSurface and evaluationMetrics | High |
| A03 | Generic request | Check fallback | R | `Investigate vehicle behavior on a test road.` | Generate | G, three runs | Compare name, weather, traffic and speed samples | Medium |
| A04 | Case and trimming | Preserve user intent | R | `  BRAKING in RAIN  ` with two outer spaces | Generate | W, displayed objective `BRAKING in RAIN` | Compare request, response and displayed text | Medium |
| A05 | Wet without braking | Exercise both keyword conditions | R | `Measure wet-road steering response.` | Generate | G despite wet intent. Flag dry scenario | Inspect road surface and metrics | High |
| A06 | Long text | Detect truncation | R | In C run `Set-Clipboard -Value ('x' * 4096)` and paste | Generate then select the response objective | G, length 4096 and intact content. No documented maximum | Compare length via section 5 helper or DevTools | Medium |
| A07 | Empty input | Prevent meaningless requests | R | Empty string | Open Agent and try Generate | Disabled | Network has no preview POST | Medium |
| A08 | Whitespace | Prevent blank submissions | R | Three spaces and a newline | Paste, then clear | Disabled throughout | No preview POST | Medium |
| A09 | Substring false positive | Detect accidental rain matching | R | `Test braking in a dry drivetrain.` | Generate | W because drivetrain contains rain. Record a defect | Verify rain and wet despite dry intent | High |
| A10 | Requested values | Detect ignored constraints | R | `Brake on wet pavement at 15 km/h for 2 runs.` | Generate and compare quantities | W retains fixed 30/50/70 and 9. Reject the poor proposal | Record requested versus generated values | High |
| B01 | Canonical mapping | Prevent lossy conversion | P | W | Compare Network JSON and review cards | One array item, camelCase fields, both numeric sample lists, three metrics and budget 9 | Section 5 schema check, no mock identifiers | Critical |
| B02 | Repeatability | Verify stateless generation | P | `$wet`, `$dry`, `$wet` | Use Revise objective between generations | W, G, W with identical first and last Drafts | Compare JSON values excluding UI state | High |
| B03 | Multiple requested scenarios | Distinguish planner and mapper | R | `Compare wet braking and dry braking in two scenarios.` | Generate | UI receives one W scenario. Separate mapper can handle compatible inputs | Check scenarios length and C01 | Medium |
| B04 | Loading and validation | Ensure review precedes save | R | `$wet` | Throttle to Slow 3G, generate once, restore normal network | Busy message, input and button disabled, then warning and valid result | Single preview POST. No accept call | High |

### C. Mapping boundaries and negative payloads

Start **each** H mutation from `Copy-Proposal`. Apply only the indicated change to `$s` (the copied specification) and submit the copy via `Send-Review`. Section 5 gives runnable commands. All negative accepts must leave Q0 unchanged. 422 indicates a malformed request or rejected generation. 409 indicates a structurally permissible Draft that differs from deterministic regeneration.

| Test ID | Test name | Objective | Preconditions | Input | Steps | Expected result | Verification | Severity |
|---|---|---|---|---|---|---|---|---|
| C01 | Multiple compatible plans | Preserve per-scenario sample lists | T | Existing fixture W plus Dry comparison, friction [0.9] | Run section 7 mapper test | Two correctly mapped scenarios sharing one budget | Inspect test assertions and schema result | High |
| C02 | Empty scenario list | Distinguish Draft from proposal | H | `$s.scenarios=@()` | Send modified review | 409 proposal_changed. Empty is legal in a manual Draft | Body and Q0 | High |
| C03 | Missing objective | Require canonical field | H | `$s.PSObject.Properties.Remove('objective')` | Send modified review | 422 validation_error | detail.loc points to objective | High |
| C04 | Empty map | Require parameters per scenario | H | `$s.scenarios[0].parameterDefinition=@{}` | Send modified review | 422 | Check parameterDefinition path | High |
| C05 | Unknown parameter | Exercise dynamic map versus allowlist | H | `$s.scenarios[0].parameterDefinition=@{unknownUnit=@(1)}` | Send modified review | 409 for this client edit. Injected unknown agent parameter returns 422 unsupported_parameter | Compare section 7 failure test | High |
| C06 | Numeric strings | Reject coercion | H | `$s.scenarios[0].parameterDefinition.speedKmh=@('30')` | Send modified review | 422 | Check numeric error path | High |
| C07 | Empty samples | Reject empty discrete list | H | `$s.scenarios[0].parameterDefinition.friction=@()` | Send modified review | 422 | Check response and Q0 | High |
| C08 | Missing metrics | Distinguish optional wire field | H | `$s.PSObject.Properties.Remove('evaluationMetrics')` | Send modified review | 409. An agent plan without metrics cannot pass internal validation | Check response | High |
| C09 | Empty metrics | Require nonempty supplied list | H | `$s.evaluationMetrics=@()` | Send modified review | 422 | Check array error | Medium |
| C10 | Invalid counts | Reject invalid budgets | H | `$s.executionPlan.runCount=0` then separate copies with -1, 1.5, $true and '9' | Submit each copy | 422 for each | Inspect runCount and Q0 | Critical |
| C11 | Changed valid count | Enforce content check | H | `$s.executionPlan.runCount=10` | Send modified review | 409 proposal_changed | No new revision or resource | Critical |
| C12 | Unknown scenario property | Block IDs from mock tools | H | `$s.scenarios[0].PSObject.Properties.Add([psnoteproperty]::new('mock_scenario_id','demo'))` | Send modified review | 422 extra field | Check Q0 and response path | Critical |
| C13 | Invalid range | Separate type and physical rules | H | `$s.scenarios[0].parameterDefinition.friction=@{min=1}` then fresh copy with `@{min=1;max=0}` | Send both | 422 missing max, 409 for structurally typed but changed reversed range | A conflict is no proof of a bound-order check | High |
| C14 | Agent disagreement | Prevent invented shared budgets | T | Empty plan list and two plans with different objectives | Run `test_generic_template_and_unrepresentable_plans` | Both mapper calls raise ProposalError | Test output and mapper branches | High |

### D–E. Review, persistence and regression

| Test ID | Test name | Objective | Preconditions | Input | Steps | Expected result | Verification | Severity |
|---|---|---|---|---|---|---|---|---|
| D01 | Preview only | Guard the persistence boundary | R | `$wet` | Record Q0, generate and wait without accepting | Preview 200 only | Same Q0, no POST accept | Critical |
| D02 | Reject | Preserve human control | P | Unchanged W | Click Reject proposal and reload Registry | List returns, no new row | Network and Q0 unchanged | Critical |
| D03 | Abandon preview | Check transient state | P | Unchanged W | Reload before saving | Empty objective form, no saved proposal | No write in Network, Q0 unchanged | High |
| D04 | Accept once | Confirm single explicit save | P | Unchanged W | Click Accept and save draft once | One 201, initial DRAFT, ai_drafted, revision 1 | Location, one new UUID, Q0 +1 and Q1 | Critical |
| D05 | Author and audit | Establish traceability | S | Saved UUID | Run Q1–Q4 before editing | Author and creator equal shell A engineer. Two expected events once each | Compare actor IDs, version and digest | Critical |
| D06 | Generation exception | Prevent partial creation | T | Existing exception fixture with private marker | Run `test_safe_failures_never_write` | 502 generation_failed on both routes | No user-scoped records, marker absent | Critical |
| D07 | Agent rejection | Preserve safe validation errors | T | Existing invalid, validation and unknown fixtures | Run same parameterized test | 422 invalid_agent_output, agent_validation_failed or unsupported_parameter | No raw objective or private text, no writes | Critical |
| D08 | Late acceptance failure | Verify atomicity including AI event | T | W and injected SQLAlchemy failure from section 7 | Run isolated rollback probe | 503, no extra Experiment, snapshot, scenario or audit event | Compare pre/post counts and Q0 | Critical |
| E01 | Registry visibility | Find stored records | S | Marker from `$wet` | Open Registry and reload | Listed as AI drafted and Draft | Match ID prefix, v1 and detail GET | High |
| E02 | Studio reload | Confirm persistence | S | Saved UUID | Open row and Ctrl+R | Same UUID, Revision 1, samples and metrics | GET body equals Q2 | Critical |
| E03 | Edit | Preserve original evidence | S | Title `F906 reviewed` | Save changes, reload, run Q1–Q4 | Revision 2 and retained origin, revision 1 unchanged | Two hashes, second SPECIFICATION_RECORDED only | Critical |
| E04 | No-op save | Avoid unnecessary revisions | S | No changes | Click Save changes, refresh | 200, version stays 1 | Same timestamps and counts | High |
| E05 | Competing editors | Prevent silent overwrite | S in two tabs | A title `First editor`, B description `Second editor` | Save A then B. In B choose Refresh and compare, Keep local Description, Apply selections for review, Save changes | 409 in B before reconciliation. Final revision 3 contains both edits | Verify each PUT version and Q2 | Critical |
| E06 | Manual regression | Protect source separation | R | Objective `Manual smoke F906` | New draft → fill Objective (required) → Create draft → reload | POST /experiments, manual, no AI badge or AI_DRAFT_ACCEPTED | GET and Q3 for that UUID | High |
| E07 | Demo separation | Prevent mock writes | R | `http://127.0.0.1:5196/experiments?mode=demo` | Open demo Experiment Studio, view existing draft, then navigate back to live Registry | Demo context retained separately | No API write or mock UUID on demo navigation | High |
| E08 | Offline preview | Check recovery | R | `$wet` | Open Agent, set DevTools Offline, generate, restore network and retry | Error, no review on failure. Successful retry shows W | Check Network and Q0 | Medium |
| E09 | Offline save | Check uncertainty handling | P | W | Set Offline before clicking accept. Restore network, check Registry separately | Error and review retained on transport failure. No automatic retry | Verify request never reached server before retry. If ambiguous, query Q0 first | High |

## 5. API and security matrix

Use shell C and [the actual route documentation](../api/engineering-agent.md). Only localhost port **8206** is allowed for these calls. Begin after sections 2.2–2.4. Use fresh shell A and shell C markers if running in parallel with other testers. The examples below use ASCII test text. `curl.exe` explicitly avoids Windows PowerShell's curl alias.

```powershell
if ($api -ne 'http://127.0.0.1:8206/api/v1' -or $agent -ne "$api/engineering-agent/draft") {
    throw 'Wrong target'
}
function Send-AgentJson([string]$Json, [switch]$Accept) {
    $uri = 'http://127.0.0.1:8206/api/v1/engineering-agent/draft'
    if ($Accept) { $uri += '/accept' }
    $Json | curl.exe --silent --show-error --include --header 'Content-Type: application/json' --data-binary '@-' $uri
}
function Send-Review($Body) {
    Send-AgentJson -Accept -Json ($Body | ConvertTo-Json -Depth 30 -Compress)
}
$apiObjective = "Compare emergency braking on wet roads at different speeds. $tag-API"
$request = @{objective=$apiObjective} | ConvertTo-Json -Compress
$preview = Invoke-RestMethod -Method Post -Uri $agent -ContentType 'application/json' -Body $request
$preview | ConvertTo-Json -Depth 30
$original = @{accepted=$true;draft=$preview.draft} | ConvertTo-Json -Depth 30 -Compress
function Copy-Proposal { $original | ConvertFrom-Json }
```

For each C or F mutation reset the body and use the exact assignment in its row. Example for C11:

```powershell
$b = Copy-Proposal
$s = $b.draft.specification
$s.executionPlan.runCount = 10
Send-Review $b
```

For A06, use this direct length check in addition to visual review:

```powershell
$longBody = @{objective=('x' * 4096)} | ConvertTo-Json -Compress
(Invoke-RestMethod -Method Post -Uri $agent -ContentType 'application/json' -Body $longBody).draft.specification.objective.Length
```

### Success and schema checks

Preview JSON input: `{"objective":"Compare emergency braking on wet roads at different speeds."}`. Expect 200, top-level `draft` and `validation`, no resource ID. The exact acceptance body is `$original` with only `accepted:true` and the unmodified `draft`. Do not send the preview's validation result. Use these commands **once**, after reviewing the printed proposal and recording Q0 for `$apiObjective`. Keep `$created` for subsequent queries.

```powershell
if ($agent -ne 'http://127.0.0.1:8206/api/v1/engineering-agent/draft') { throw 'Wrong target' }
if ((Read-Host 'Type ACCEPT after reviewing the proposal') -cne 'ACCEPT') { throw 'Not accepted' }
$r = Invoke-WebRequest -UseBasicParsing -Method Post -Uri "$agent/accept" -ContentType 'application/json' -Body $original
$r.StatusCode
$r.Headers['Location']
$created = $r.Content | ConvertFrom-Json
$created | Select-Object id,createdBy,sourceType,status,specificationVersion,schemaVersion
$detail = Invoke-RestMethod "$api/experiments/$($created.id)"
$detail | ConvertTo-Json -Depth 30
```

Expect 201, `/api/v1/experiments/{id}`, server UUIDs, `ai_drafted`, `DRAFT`, version 1, `schema:experiment@1`, UTC timestamps and null sourceExperimentId and failureCategory. GET returns 200. Validate both shapes with the checked-in schema and test format checker. The command runs from the repository root, with the same shell C variables. It uses stdin only.

```powershell
$check = @'
import json, sys, runpy
from jsonschema import Draft202012Validator
data = json.load(sys.stdin)
suite = runpy.run_path("backend/tests/test_experiment_contract.py")
schema, fmt = suite["SCHEMA"], suite["FORMATS"]
draft_schema = {**schema, "$ref":"#/$defs/ExperimentDraft"}
p = data["preview"]
assert p["validation"] == {"valid":True, "errors":[]}
Draft202012Validator(draft_schema,format_checker=fmt).validate(p["draft"])
for row in (data["created"], data["detail"]):
    Draft202012Validator(schema,format_checker=fmt).validate(row)
    assert row["specification"] == p["draft"]["specification"]
    assert (row["status"],row["sourceType"],row["specificationVersion"]) == ("DRAFT","ai_drafted",1)
assert data["detail"] == data["created"]
print("Draft, response and reload match")
'@
$packet = @{preview=$preview;created=$created;detail=$detail} | ConvertTo-Json -Depth 30 -Compress
$encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($check))
$packet | & .\backend\.venv\Scripts\python.exe -B -c "import sys,base64;sys.path.insert(0,'backend');exec(base64.b64decode(sys.argv[1]))" $encoded
```

### F. Endpoint and safety cases

For F01–F03 pass each exact JSON string to `Send-AgentJson`. For valid but intentionally replayed submissions, keep separate UUIDs. Do not use real secrets even in negative cases.

| Test ID | Test name | Objective | Preconditions | Input | Steps | Expected result | Verification | Severity |
|---|---|---|---|---|---|---|---|---|
| F01 | Preview shape | Check HTTP contract | H | `$request` | `Send-AgentJson $request` | 200 W, validation true, empty errors | Compare section 3 and Q0 | High |
| F02 | Bad objective | Prevent invalid generation | H | `{}`, `{"objective":""}`, `{"objective":"   "}`, `{"objective":null}`, `{"objective":42}` | Send each | 422 validation_error | Inspect loc, type, msg and absence of submitted values | High |
| F03 | Malformed JSON | Ensure safe parse failure | H | `{"objective":` | `Send-AgentJson '{"objective":'` | 422 JSON parsing error | No trace or record | High |
| F04 | Acceptance required | Block implicit saves | H | Fresh `$b` each time. Remove accepted, or set it to false, 1, null or string true | Use `$b.PSObject.Properties.Remove('accepted')` or `$b.accepted=$false` etc., Send-Review | All 422. Boolean false gives http_error / acceptance_required. Missing or wrong type gives validation_error | No Q0 change | Critical |
| F05 | Forged authorship | Protect ownership and source | H | `{"objective":"Brake","createdBy":"forged"}` and extras `actorId`, `createdBy`, `sourceType`, `status`, `approvedBy` | Send preview. On separate copies add `$b.PSObject.Properties.Add([psnoteproperty]::new('actorId','forged'))` replacing key for each | 422, no identity override | Inspect fields and Q0 | Critical |
| F06 | Successful acceptance | Check atomic creation | H | `$original` | Use success commands once | 201, Location, full saved resource, GET 200 | Schema check and Q0–Q4 | Critical |
| F07 | Valid edited proposal | Block forged details | H | `$s.scenarios[0].weather='clear'` | Send modified review | 409, detail.code proposal_changed | Q0 unchanged. UI should request regeneration | Critical |
| F08 | Same-template change | Identify missing binding | H, isolated writes allowed | `$s.objective="Another wet braking question $tag-ALT"` | Send modified review once | Current server can return 201 because all derived fields match. Record as review-integrity gap | Look up new UUID and modified objective in Q1–Q2 | Critical |
| F09 | Replay | Determine duplicate risk | F06 complete, isolated writes allowed | Original identical `$original` | `Send-AgentJson -Accept -Json $original` once more | Current implementation expects another 201 and distinct UUID. No idempotency key | Q5 shows equal initial hashes. Do not count revisions as new Experiments | High |
| F10 | Mock identity injection | Protect scenario ownership | H | Add `id` with value `scen-eb-wet` using C12 technique | Send modified review | 422 | Q0 unchanged. Compare Q4 for normal save | High |
| F11 | Disabled identity | Prevent misuse outside development | T | Existing production-mode test fixture only | Run `test_non_development_rejected_before_generation` | 503 before graph invocation | No writes for fixture actor. Do not change a real deployment | Critical |
| F12 | Safety boundary | Prevent unintended execution | P and S | W | Inspect both Network request sequences, OpenAPI paths, server events and graph edges | Preview, accept and resource reads only. No queue, approval, execution or simulator calls | Q1 status DRAFT, Q3 events, no execution route invoked | Critical |
| F13 | Lost preview binding | Assess fabricated review risk | H | Unmodified `$original` sent from a fresh client with no review state | In isolated test only, send exactly as F09 | No token, time limit or session check. Current content match can pass at any age | Compare UUID and Q5. A matching proposal is not proof of review | Critical |
| F14 | Sanitization | Check private data handling | T | Private marker in `test_safe_failures_never_write` | Run all four variants | 422 or 502 with sanitized detail.code and errors. No input, traceback or raw exception | Inspect response assertions. Separately review local logs with synthetic data only | Critical |

The preview route validates a nonblank objective, not domain relevance. The agent validation tool checks objective, metrics and budget. Unrecognized internal parameters cause 422. A generic graph exception becomes 502. An invalid request can fail before the graph runs. If a previously seen response still matches the current template, elapsed time alone does not cause 409.

## 6. Read-only PostgreSQL verification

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

One W acceptance in isolation should change the four actor totals by +1, +1, +2 and +1. A rejected, failed or preview-only request should change none. Use the returned UUID for the rest.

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

## 7. Automated verification

### Backend · PowerShell

Use the backend interpreter explicitly to avoid the repository root environment. Start a new shell for offline checks:

```powershell
Set-Location D:\Grad_Proj\TwinLab-AI\backend
$py = '.\.venv\Scripts\python.exe'
$env:TWINLAB_POSTGRES_TESTS = '0'
& $py -m pytest -p no:cacheprovider -o addopts="" -q -rs
& $py -m pytest -v tests/test_assistant_agent.py tests/test_assistant_agent_schemas.py
& $py -m pytest -v tests/test_contract_schemas.py tests/test_experiment_contract.py
& $py -m pytest -v tests/test_engineering_agent_api.py -k 'mapping or generic or invalid_input'
& $py -m ruff check .
```

A skipped PostgreSQL fixture is not a passing integration test. For static analysis from the repository root, use an existing Pyright executable or the cached npm checker. No dependency installation is required when the cache is populated.

```powershell
Set-Location D:\Grad_Proj\TwinLab-AI
npm.cmd exec --offline --yes --package=pyright -- pyright --pythonpath backend/.venv/Scripts/python.exe --pythonversion 3.12 backend/app backend/tests backend/migrations scripts
```

If uncached, report Pyright unavailable or use the same arguments with an installed `pyright`. Do not change dependencies for this run.

### PostgreSQL · separate shell, explicit opt-in

Repeat the **first** block of section 2.2 in the new shell, including the guard. Do not launch a second server. These tests use `twinlab_test` and some commit unique users, Experiments and events. Close the shell after use. Do not proceed on a failed guard or migration mismatch.

```powershell
if ($env:TWINLAB_POSTGRES_TESTS -ne '1') { throw 'Test opt-in required' }
$guard | & $py -
if ($LASTEXITCODE -ne 0) { throw 'Stop. Database guard failed.' }
& $py -m alembic current
& $py -m alembic check
```

Require `f90003 (head)` and no new upgrade operations. Alembic comparison does not validate trigger bodies. Do not migrate to address a discrepancy during verification.

```powershell
& $py -m pytest -v tests/test_engineering_agent_api.py
& $py -m pytest -v tests/test_engineering_agent_api.py::test_mapping_preserves_discrete_samples_and_multiple_scenarios
& $py -m pytest -v tests/test_engineering_agent_api.py::test_safe_failures_never_write
& $py -m pytest -v tests/test_experiment_api.py
& $py -m pytest -v tests/test_experiment_postgres.py -k 'not test_immutable_history'
& $py -m pytest -v -k 'not test_immutable_history'
```

The final line includes preceding modules. Do not sum overlapping totals. The failure test injects graph exceptions, malformed plans, validation failures and unsupported parameters on both endpoints. The existing general Experiment rollback test covers shared persistence but does not specifically fail the AI audit insert.

**Full-suite command reference only.** The existing parameterized `test_immutable_history` deliberately attempts forbidden row changes, including deletion, expecting database refusal. Under this task's restrictions do **not** run that test or these unrestricted commands. For a separately authorized isolated run, the exact commands are `& $py -m pytest -v tests/test_experiment_postgres.py` and `& $py -m pytest -v` after the same guard. Use `& $py -m pytest --collect-only -q` to inventory the full suite without executing tests. Record exclusions and skips separately.

### D08 · optional late-failure probe on the dedicated test DB

This is a proposed one-process test, not an application patch. Use a fresh backend PowerShell window. Repeat section 2.2 through the actor selection, omitting the final uvicorn command. The probe checks the actor and database again, raises a SQLAlchemy exception immediately before the extra AI audit insert and compares totals. It does not touch a running service. Run with other writers paused. A defect could leave a test row, so use only the guarded test database.

```powershell
@'
from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlalchemy.exc import SQLAlchemyError
from app.main import app
from app.core.config import get_settings
from app.core.database import get_engine, verify_test_database
from app.modules.experiments.models import AuditEvent
engine = get_engine()
settings = get_settings()
if settings.app_env != "development" or not settings.development_engineer_id:
    raise SystemExit("Missing test actor")
def counts():
    with engine.connect() as c:
        verify_test_database(c)
        return tuple(c.scalar(text("SELECT count(*) FROM " + table)) for table in
            ("experiment", "experiment_specification_version", "scenario", "audit_event"))
before = counts()
called = []
@event.listens_for(AuditEvent, "before_insert")
def fail(mapper, connection, target):
    if target.event_type == "AI_DRAFT_ACCEPTED":
        called.append(True)
        raise SQLAlchemyError("synthetic-private-marker")
url = "/api/v1/engineering-agent/draft"
with TestClient(app) as client:
    preview = client.post(url,json={"objective":"Wet braking rollback " + uuid4().hex})
    assert preview.status_code == 200
    r = client.post(url + "/accept",json={"accepted":True,"draft":preview.json()["draft"]})
    assert called and r.status_code == 503 and "synthetic-private-marker" not in r.text
assert counts() == before
print("Late audit failure rolled back")
'@ | & $py -
```

### Frontend · PowerShell

```powershell
Set-Location D:\Grad_Proj\TwinLab-AI\frontend
node --version
npm.cmd test
node --test tests/agentDraft.test.mjs
node --test tests/liveDrafts.test.mjs
.\node_modules\.bin\tsc.cmd --noEmit
npm.cmd run lint
npm.cmd run build
```

Expect successful exit codes. The package lint command runs TypeScript, not ESLint. The build performs TypeScript checking and Vite bundling. Node service tests use mocked fetch and inspect state callbacks. They do not use either database. A test name mentioning Studio does not establish actual route navigation. Run the browser walkthrough too.

## 8. Engineering quality assessment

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

For each case record `ID, revision/commit, input marker, observed output, HTTP result, database deltas, quality scores, evidence, verdict, issue owner`. Use Pass / Fail / Blocked / Not run for the functional test and a separate engineering decision (suitable for further review / revise / reject). Never average away an unsafe condition. A01 could meet W structurally but still need physical justification. A09 is an implementation match and an engineering failure.

## 9. Security and safety verification

| Boundary | How to check | Stop condition |
|---|---|---|
| Execution isolation | F12 plus graph.py edges and tools.py. Run the existing disabled-simulation tests only, with no adapter connected. | Any launch call, execution grant or state beyond DRAFT. |
| Actor integrity | F05, F11, Q1 and Q3. Compare against the server-selected test actor. | Client ownership, incorrect author or a production-mode success. |
| Proposal integrity | C10–C12 and F07–F09, F13. Compare schema-invalid input, well-typed mismatches and reproducible substitutions. | Acceptance of malformed output or an unreviewed change. Document the known substitution/replay gaps even if expected. |
| Transaction safety | D06–D08 with before/after counts and synthetic errors. | Orphan record, missing event, revision advanced on failure or raw internal data in the response. |
| Scenario origin | Q4 and wire inspection, including the generated scenario's nested fields. | A mock tool ID or demo reference becomes persistent input. |
| Confidentiality | F02–F03, F14. Use synthetic markers only. Inspect error responses and logs separately. Redact connection URLs, identities and objectives from shared evidence. | Secrets, submitted content echoed on failure or stack traces in HTTP responses. Normal successful proposals intentionally include their objective. |

No action in this guide approves an experiment for execution. No live simulator, external model, model adapter or API key is needed. The local engineer setting is a shared development identity, not authentication or evidence that a particular human reviewed a proposal.

## 10. Acceptance checklist

Use unchecked boxes until evidence is attached. “Fully tested” describes completed coverage. Release readiness additionally requires resolving or explicitly accepting identified risks. No unchecked critical case should be treated as passing.

**Automated completion**

- [ ] Record HEAD, working tree, interpreter, Node version, selected DB and migrations.
- [ ] Run offline and authorized database suites. Report actual counts, skipped cases and excluded tests separately. Record blocked destructive-attempt checks explicitly.
- [ ] Verify agent core, API, mapper, contract, transactional, frontend, TypeScript, lint, build, Ruff, Pyright and Alembic results.

**Manual browser**

- [ ] A01–B04 recorded, including ambiguous objectives and fallback quality.
- [ ] D01–D04 show explicit review, rejection, refresh loss before acceptance and one save.
- [ ] E01–E09 show Registry/Studio navigation, durable edits, conflict recovery, manual creation and demo separation.

**Database**

- [ ] Q0 unchanged on preview, rejection and failures. Q1 confirms source, version, creator and author.
- [ ] Q2 confirms historical content and digest equality. Q3 confirms both initial audit events exactly once. Q4 confirms scenario ownership.
- [ ] Q5 and F09 establish the actual duplicate risk. Late AI event failure has rollback evidence or a documented blocker.

**Engineering quality**

- [ ] Record each quality dimension independently for wet braking, dry handling and an unrelated vehicle objective.
- [ ] Review ignored constraints, missing metrics, assumptions, sample semantics and the A09 false positive with an engineer.
- [ ] No structural result is presented as proof of physical validity.

**Security and safety**

- [ ] C01–C14 and F01–F14 assessed. Forged fields, malformed, changed, substituted and replayed proposals are distinguished.
- [ ] Inspect failure responses and audit ownership. Record limitations of the shared actor and stateless review.
- [ ] Confirm absence of execution and approval side effects. Assign owners to every unresolved high/critical issue.

## 11. Known limitations and defects to triage

1. **Review binding · critical before relying on human consent.** The acceptance endpoint trusts the submitted objective as the regeneration input. A matching new objective can pass without a matching original preview. No review ID, expiry, actor-bound token or one-time consumption exists. Even exact content can be submitted without a prior server-recorded preview. F08 and F13 characterize this gap.
2. **Duplicate saves · high.** The acceptance POST has no idempotency key. Disabled UI buttons reduce repeated clicks but cannot prevent network retries, separate tabs or direct replay. A lost response is ambiguous. Check Q0/Q5 before retrying.
3. **Semantic mismatch · high.** Matching substrings can confuse drivetrain with rain. Generic output can ignore requested engineering variables, speed, weather and budget. The graph emits one scenario. The separate multi-plan helper is not a multi-scenario user feature.
4. **Validation limits.** Agent checks cover objective, metric presence and run budget. The internal budget is 1–10,000. The canonical Draft allows incomplete content. The UI checks representability in Studio. None validates dynamics, detailed sampling, simulator compatibility or safety. Non-finite numbers are outside standard JSON. Exercise them in schema tests rather than relying on client-specific invalid JSON encoding.
5. **Operational limits.** Preview and rejection are transient. No review history is stored before acceptance. No explicit objective length limit appears in the request model. A 4,096-character sample is not a capacity or load test. The review screen shows a success summary and error messages rather than a complete validation report.
6. **Coverage gap.** Mocked frontend tests exercise functions, not actual DOM behavior. Existing API failure tests cover pre-write errors. They do not in themselves prove rollback after insertion of the AI-specific audit event fails.

## 12. Recommended prerequisites for Task 07

- Resolve consent binding, stale-preview handling and duplicate submission semantics. Bind the reviewed normalized content and version to the engineer, define expiry and retry behavior, and verify atomic consumption before using acceptance as a trusted human checkpoint.
- Add repeatable browser and late-transaction regression coverage. Keep tests isolated with explicit database verification and avoid destructive cleanup.
- Address keyword false positives and ignored constraints. Surface unsupported requests and require explicit confirmation of engineering assumptions.
- Define deterministic versioned engineering constraints, units, parameter bounds and metric requirements. Bind validation evidence to the exact saved revision and invalidate it on changes.
- Keep execution authorization separate. Require authenticated human permission and a server-side gate before any future simulator integration. Treat the present development identity as local-only.

These are recommendations. No Task 07 functionality is introduced here.
