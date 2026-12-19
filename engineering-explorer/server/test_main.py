from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from server.main import app

client = TestClient(app)
url = "/explorer/api/v1/proposals"


@pytest.mark.parametrize(("objective", "runs"), [("Wet braking", 9), ("Parking", 3)])
def test_baseline(monkeypatch, objective, runs):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with patch(
        "app.modules.agents.engineering_agent.graph.generate_llm_experiment"
    ) as llm:
        response = client.post(
            url, json={"objective": f" {objective} ", "planner": "baseline"}
        )
        llm.assert_not_called()
    assert response.status_code == 200
    data = response.json()
    assert data["draft"]["objective"] == objective
    assert data["draft"]["number_of_runs"] == runs
    assert data["validation"] == {"valid": True, "errors": []}
    assert data["scenario"]["mock_scenario_id"]


@pytest.mark.parametrize("value", ["", "   ", None, 42, "x" * 4001])
def test_invalid(value):
    assert (
        client.post(url, json={"objective": value, "planner": "baseline"}).status_code
        == 422
    )


def test_reject_other_modes():
    assert (
        client.post(url, json={"objective": "test", "planner": "llm"}).status_code
        == 422
    )
    body = {"objective": "test", "planner": "baseline", "use_llm": True}
    assert client.post(url, json=body).status_code == 422


def test_failure():
    with patch(
        "server.main.create_experiment_draft", side_effect=RuntimeError("internal")
    ):
        response = client.post(url, json={"objective": "test", "planner": "baseline"})
    assert response.status_code == 500
    assert "internal" not in response.text


def test_unexpected_host():
    assert (
        client.get("/openapi.json", headers={"Host": "unexpected.invalid"}).status_code
        == 400
    )


def test_redaction_preserves_structure(monkeypatch):
    from server.main import redact

    monkeypatch.setenv("GOOGLE_API_KEY", "draft")
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-credential")
    assert redact(
        {
            "draft": {
                "parameter_ranges": {"synthetic-credential": [1]},
                "objective": "draft",
            }
        }
    ) == {"draft": {"parameter_ranges": {"[redacted]": [1]}, "objective": "[redacted]"}}
