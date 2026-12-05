import json
from pathlib import Path
from unittest.mock import patch

from jsonschema import Draft202012Validator

CONTRACTS_DIRECTORY = (
    Path(__file__).resolve().parents[2] / "contracts" / "api" / "v1"
)


def assert_response_matches_contract(response, schema_name: str) -> None:
    schema = json.loads(
        (CONTRACTS_DIRECTORY / schema_name).read_text(encoding="utf-8")
    )
    Draft202012Validator(schema).validate(response.json())


def test_health_endpoint(client) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "twinlab-backend",
    }
    assert_response_matches_contract(response, "health.schema.json")


@patch("app.api.v1.endpoints.health.check_database_connection", return_value=True)
def test_ready_endpoint_success(_mock_check, client) -> None:
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "database": "connected",
    }
    assert_response_matches_contract(response, "readiness.schema.json")


@patch("app.api.v1.endpoints.health.check_database_connection", return_value=False)
def test_ready_endpoint_database_unavailable(_mock_check, client) -> None:
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "database": "disconnected",
    }
    assert_response_matches_contract(response, "readiness.schema.json")
