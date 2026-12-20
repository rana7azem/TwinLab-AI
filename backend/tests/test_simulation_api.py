def test_demo_run_success(client) -> None:
    response = client.post(
        "/api/v1/simulation/demo-run", json={"scenario": "normal_driving"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["scenario"] == "normal_driving"
    assert body["status"] == "succeeded"
    assert body["steps"] == 100
    assert body["telemetry"]
    assert "final_agent_decision" in body


def test_demo_run_rejects_invalid_scenario(client) -> None:
    response = client.post(
        "/api/v1/simulation/demo-run", json={"scenario": "unknown"}
    )

    assert response.status_code == 422
    assert response.json()["status"] == "validation_error"
