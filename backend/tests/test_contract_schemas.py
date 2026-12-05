import json
from pathlib import Path

from jsonschema import Draft202012Validator

CONTRACTS_DIRECTORY = Path(__file__).resolve().parents[2] / "contracts"
JSON_SCHEMA_DRAFT_2020_12 = "https://json-schema.org/draft/2020-12/schema"


def test_contract_schemas_are_valid_and_have_unique_ids() -> None:
    schema_paths = sorted(CONTRACTS_DIRECTORY.rglob("*.schema.json"))

    assert schema_paths

    schema_ids: set[str] = set()
    for schema_path in schema_paths:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        assert schema["$schema"] == JSON_SCHEMA_DRAFT_2020_12
        assert schema["$id"] not in schema_ids
        schema_ids.add(schema["$id"])
