import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError

from app.api.v1.experiments import ExperimentDraft, ExperimentResponse, ReplaceExperimentDraft

ROOT = Path(__file__).resolve().parents[2]
API = ROOT / "contracts/api/v1"
SCHEMA = json.loads((API / "experiment.schema.json").read_text(encoding="utf-8"))
FIXTURES = API / "fixtures/experiment"
MODELS = {
    "create": ExperimentDraft,
    "replace": ReplaceExperimentDraft,
    "response": ExperimentResponse,
}
FORMATS = FormatChecker()


@FORMATS.checks("date-time", raises=ValueError)
def calendar_date(value):
    # The UTC syntax is constrained separately by the schema pattern.
    if isinstance(value, str):
        datetime.fromisoformat(value)
    return True


def assert_contract(kind, payload, valid):
    model = MODELS[kind]
    schema = SCHEMA
    if kind != "response":
        schema = {**SCHEMA, "$ref": f"#/$defs/{model.__name__}"}
    validator = Draft202012Validator(schema, format_checker=FORMATS)
    errors = list(validator.iter_errors(payload))
    assert bool(errors) != valid, errors
    if valid:
        parsed = model.model_validate_json(json.dumps(payload))
        assert json.loads(parsed.model_dump_json(by_alias=True)) == payload
        assert model.model_validate(payload) == parsed
    else:
        with pytest.raises(ValidationError) as caught:
            model.model_validate_json(json.dumps(payload))
        assert caught.value.errors()[0]["loc"]


@pytest.mark.parametrize("path", sorted(FIXTURES.glob("*/*.json")), ids=lambda p: p.stem)
def test_shared_fixture(path):
    assert_contract(
        path.stem.split("-")[0],
        json.loads(path.read_text(encoding="utf-8")),
        path.parent.name == "valid",
    )


def example(name):
    return json.loads((FIXTURES / f"valid/{name}.json").read_text(encoding="utf-8"))


def test_required_fields_and_closed_objects():
    for name in ("create-wet-road", "replace-basic", "response-basic"):
        kind = name.split("-")[0]
        payload = example(name)
        for key in payload:
            assert_contract(kind, {k: v for k, v in payload.items() if k != key}, False)
        assert_contract(kind, {**payload, "approvedBy": "engineer"}, False)
    assert_contract("create", example("response-basic"), False)
    assert_contract("response", example("create-basic"), False)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("objective",), " \t"),
        (("name",), None),
        (("evaluationMetrics",), []),
        (("evaluationMetrics",), [""]),
        (("executionPlan", "runCount"), True),
        (("executionPlan", "runCount"), "3"),
        (("executionPlan", "runCount"), 1.5),
        (("executionPlan", "variationMethod"), "unknown"),
        (("scenarios", 0, "id"), "scen-demo"),
        (("scenarios", 0, "parameterDefinition"), {" ": [1]}),
        (("scenarios", 0, "parameterDefinition"), {"speedKmh": []}),
        (("scenarios", 0, "parameterDefinition"), {"speedKmh": ["30"]}),
        (("scenarios", 0, "parameterDefinition"), {"speedKmh": {"min": 1}}),
    ],
)
def test_invalid_nested_fields(path, value):
    payload = example("create-wet-road")
    node = payload["specification"]
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    assert_contract("create", payload, False)


def test_integral_json_number_and_random_method():
    payload = example("create-basic")
    payload["specification"]["executionPlan"] = {"runCount": 1.0, "variationMethod": "random"}
    assert_contract("create", payload, True)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("createdAt", "2026-02-30T00:00:00Z"),
        ("updatedAt", "2026-02-01T00:00:00"),
        ("specificationVersion", 0),
        ("schemaVersion", "schema:experiment@2"),
        ("sourceType", "mock"),
        ("createdBy", None),
    ],
)
def test_response_constraints(key, value):
    assert_contract("response", {**example("response-basic"), key: value}, False)


def test_enum_parity():
    for key, definition in (("status", "ExperimentStatus"), ("sourceType", "SourceType")):
        values = SCHEMA["$defs"][definition]["enum"]
        assert set(
            ExperimentResponse.model_fields[
                "status" if key == "status" else "source_type"
            ].annotation.__args__
        ) == set(values)
        for value in values:
            assert_contract("response", {**example("response-basic"), key: value}, True)


def test_typescript_matches_schema():
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/experiment_types.py"), "--check"], check=True
    )
