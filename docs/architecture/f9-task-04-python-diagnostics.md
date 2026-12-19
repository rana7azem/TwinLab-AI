# Task 04 · Python diagnostics review

The latest VS Code Python Language Server log entry inspected for TwinLab-AI selected backend/.venv/Scripts/python.exe (Python 3.12.10) after an earlier selection of the root Python 3.14 environment. Workspace checking stayed at standard. The live Problems panel was unavailable. The messages below are from Pyright 1.1.414 using the backend interpreter and Python 3.12, with paths relative to backend and one-based locations before edits. Identical diagnostics are grouped across locations.

All 36 Python files in backend/app, backend/tests, backend/migrations and scripts were checked. The initial 47 errors fell to zero errors and zero warnings. The 23 importable app submodules loaded successfully. The API route, Pydantic DTO declarations, session configuration and conftest had no diagnostics. JSONB columns were already mapped correctly, and their Python annotations now describe string-keyed objects. The nullable accesses came from Session.get.

## Resolution

- **Experiment responses.** The generated Pydantic alias names work at runtime but are missing from the inferred constructor. Use model_validate on the canonical mapping, including nested JSONB specification data, so Pydantic checks aliases and literal values at the boundary.
- **PostgreSQL and HTTP tests.** Use get_one when a row is required, retaining get for absence assertions. Narrow the driver exception to psycopg.Error and require a SQLSTATE before comparing it. The former code assumed both values existed.
- **Contract and settings tests.** Inspect Literal types with typing.get_args. Use a test Settings subclass with dotenv disabled and a typed SecretStr instead of the dynamic constructor option.
- **Agent state and tests.** Distinguish partial graph input from completed output. Preserve missing-key failures at intermediate stages and explicitly check the nullable scenario in the successful path. Construct the nested ScenarioDraft in the budget test. The graph nodes, edges, templates and tools remain unchanged.

## Verification

With TWINLAB_POSTGRES_TESTS=1 the connection guard verified twinlab_test. All 103 tests passed, including 15 persistence tests and 11 API tests. The initial sandbox run could not write the pytest cache. The normal-permission rerun passed without warnings. Ruff passed and Alembic reported f90003 at head with no pending schema operations.

## Original diagnostic messages

### app/modules/agents/engineering_agent/graph.py

`reportTypedDictNotRequiredAccess` at 70:44, 78:44

```text
Could not access item in TypedDict
  "draft" is not a required key in "EngineeringAgentState", so access may result in runtime exception
```

`reportTypedDictNotRequiredAccess` at 76:12

```text
Could not access item in TypedDict
  "validation" is not a required key in "EngineeringAgentState", so access may result in runtime exception
```

`reportReturnType` at 104:12

```text
Type "dict[str, Any] | Any" is not assignable to return type "EngineeringAgentState"
  Type "dict[str, Any] | Any" is not assignable to type "EngineeringAgentState"
    "dict[str, Any]" is not assignable to "EngineeringAgentState"
```

### app/modules/experiments/service.py

`reportCallIssue` at 37:12

```text
Arguments missing for parameters "created_by", "source_type", "source_experiment_id", "failure_category", "created_at", "updated_at", "specification_version", "schema_version"
```

`reportCallIssue` at 39:9

```text
No parameter named "createdBy"
```

`reportCallIssue` at 40:9

```text
No parameter named "sourceType"
```

`reportCallIssue` at 41:9

```text
No parameter named "sourceExperimentId"
```

`reportCallIssue` at 43:9

```text
No parameter named "failureCategory"
```

`reportCallIssue` at 44:9

```text
No parameter named "createdAt"
```

`reportCallIssue` at 45:9

```text
No parameter named "updatedAt"
```

`reportCallIssue` at 46:9

```text
No parameter named "specificationVersion"
```

`reportCallIssue` at 47:9

```text
No parameter named "schemaVersion"
```

### tests/test_assistant_agent.py

`reportTypedDictNotRequiredAccess` at 14:12, 26:12

```text
Could not access item in TypedDict
  "validation" is not a required key in "EngineeringAgentState", so access may result in runtime exception
```

`reportTypedDictNotRequiredAccess` at 15:12, 16:12, 17:12, 18:12, 19:12, 27:12, 28:12, 29:12, 71:38, 72:42, 73:12

```text
Could not access item in TypedDict
  "draft" is not a required key in "EngineeringAgentState", so access may result in runtime exception
```

`reportTypedDictNotRequiredAccess` at 20:12

```text
Could not access item in TypedDict
  "scenario" is not a required key in "EngineeringAgentState", so access may result in runtime exception
```

`reportOptionalSubscript` at 20:12

```text
Object of type "None" is not subscriptable
```

`reportArgumentType` at 40:34

```text
Argument of type "dict[Any, Any]" cannot be assigned to parameter "input" of type "EngineeringAgentState | Command[Unknown] | None" in function "invoke"
  Type "dict[Any, Any]" is not assignable to type "EngineeringAgentState | Command[Unknown] | None"
    "dict[Any, Any]" is not assignable to "EngineeringAgentState"
    "dict[Any, Any]" is not assignable to "Command[Unknown]"
    "dict[Any, Any]" is not assignable to "None"
```

`reportArgumentType` at 58:9

```text
Argument of type "dict[str, dict[str, Any]]" cannot be assigned to parameter "state" of type "EngineeringAgentState" in function "prepare_mock_scenario"
  "objective" is required in "EngineeringAgentState"
```

`reportArgumentType` at 79:18

```text
Argument of type "dict[str, str]" cannot be assigned to parameter "scenario" of type "ScenarioDraft" in function "__init__"
```

### tests/test_database.py

`reportCallIssue` at 15:72, 31:25

```text
No parameter named "_env_file"
```

### tests/test_experiment_api.py

`reportOptionalMemberAccess` at 85:43, 86:43

```text
"specification" is not a known attribute of "None"
```

### tests/test_experiment_contract.py

`reportAttributeAccessIssue` at 129:26

```text
Cannot access attribute "__args__" for class "TypeForm[Any]"
  Attribute "__args__" is unknown
```

`reportOptionalMemberAccess` at 129:26

```text
"__args__" is not a known attribute of "None"
```

### tests/test_experiment_postgres.py

`reportAttributeAccessIssue` at 149:29, 175:29, 200:29

```text
Cannot access attribute "sqlstate" for class "BaseException"
  Attribute "sqlstate" is unknown
```

`reportOptionalMemberAccess` at 149:29, 175:29, 200:29

```text
"sqlstate" is not a known attribute of "None"
```

`reportOptionalMemberAccess` at 195:32, 205:40

```text
"specification_version" is not a known attribute of "None"
```

`reportOptionalMemberAccess` at 206:43, 207:43

```text
"specification" is not a known attribute of "None"
```
