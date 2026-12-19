import json
import multiprocessing
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from server import main
from server.worker import run_worker

models = ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite"]
base = {"objective": "wet braking", "planner": "baseline"}
url = "/explorer/api/v1/executions/"


def mocked(pipe, objective, model):
    with patch(
        "app.modules.agents.engineering_agent.llm_planner.ChatGoogleGenerativeAI"
    ) as chat:
        planner = chat.return_value.with_structured_output.return_value
        if objective in ("fail", "network", "timeout", "authentication", "quota"):
            error = {"network": ConnectionError, "timeout": TimeoutError}.get(
                objective, RuntimeError
            )("private-secret")
            error.status_code = {"authentication": 401, "quota": 429}.get(objective)
            planner.invoke.side_effect = error
        elif objective == "structured_output":
            planner.invoke.return_value = {}
        else:

            def reply(_):
                return {
                    "scenario": {
                        "name": chat.call_args.kwargs["model"],
                        "environment": "road",
                        "weather": "rain",
                        "road_surface": "wet",
                        "traffic_level": "low",
                    },
                    "parameter_ranges": [{"name": "speed", "values": [1]}],
                    "evaluation_metrics": ["distance"],
                    "number_of_runs": 1,
                }

            planner.invoke.side_effect = reply
        run_worker(pipe, objective, model)


def stalled(*args):
    time.sleep(60)


def read(client, body, path=None):
    response = client.post(path or url + str(uuid4()), json=body)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    return [json.loads(line[6:]) for line in response.text.splitlines() if line]


def test_real_tasks():
    with TestClient(main.app) as client:
        events = read(client, base)
    names = [
        "understand_request",
        "plan_experiment",
        "validate_plan",
        "prepare_mock_scenario",
    ]
    assert [item["node"] for item in events[:-1]] == [
        n for n in names for _ in range(2)
    ]
    for start, end in zip(events[:-1:2], events[1::2], strict=True):
        assert start["status"] == "running"
        assert end["status"] == "completed" and end["ms"] >= 0 and end["update"]
    assert events[-1]["proposal"]["draft"]["number_of_runs"] == 9


def test_missing_key(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with TestClient(main.app) as client:
        body = dict(base, planner="llm", model=models[0])
        response = client.post(url + str(uuid4()), json=body)
        assert response.status_code == 503
        assert response.json()["category"] == "missing_credentials"
        for bad in [
            dict(base, model=models[0]),
            dict(body, model="other"),
            dict(base, planner="llm"),
        ]:
            assert client.post(url + str(uuid4()), json=bad).status_code == 422


def test_isolated_models(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "private-secret")
    monkeypatch.setattr(main, "run_worker", mocked)
    with TestClient(main.app) as client, ThreadPoolExecutor(2) as pool:
        pending = [
            pool.submit(read, client, dict(base, planner="llm", model=m))
            for m in models
        ]
        for future, model in zip(pending, models, strict=True):
            end = future.result()[-1]
            assert end["proposal"]["draft"]["scenario"]["name"] == model
            assert end["model"] == model and end["planner"] == "llm"
        result = read(
            client, dict(base, objective="fail", planner="llm", model=models[0])
        )
        assert result[-1]["type"] == "error" and "private-secret" not in str(result)
        assert result[-1]["category"] == "unknown_provider"
        assert all("proposal" not in event for event in result)


def test_stop_workers(monkeypatch):
    before = {p.pid for p in multiprocessing.active_children()}
    monkeypatch.setattr(main, "run_worker", stalled)
    monkeypatch.setattr(main, "DEADLINE", 0.3)
    with (
        TestClient(main.app) as client,
        ThreadPoolExecutor(1) as pool,
        patch.object(
            main.context.Process,
            "kill",
            autospec=True,
            side_effect=main.context.Process.kill,
        ) as kill,
    ):
        assert "timed out" in read(client, base)[-1]["message"]
        monkeypatch.setattr(main, "DEADLINE", 5)
        path = url + str(uuid4())
        pending = pool.submit(read, client, base, path)
        for _ in range(100):
            if client.delete(path).json()["requested"]:
                break
            time.sleep(0.01)
        assert pending.result()[-1]["type"] == "cancelled"
        assert kill.call_count == 2
        assert not main.active
        assert {p.pid for p in multiprocessing.active_children()} <= before


def test_no_retry_or_fallback():
    import pytest
    from app.modules.agents.engineering_agent.graph import engineering_agent

    with patch(
        "app.modules.agents.engineering_agent.llm_planner.ChatGoogleGenerativeAI"
    ) as chat:
        planner = chat.return_value.with_structured_output.return_value
        planner.invoke.side_effect = TimeoutError()
        with pytest.raises(TimeoutError):
            engineering_agent.invoke({"objective": "wet braking", "use_llm": True})
        assert chat.call_args.kwargs["max_retries"] == 0
        chat.assert_called_once()
        planner.invoke.assert_called_once()


def test_provider_failures(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "different-key")
    monkeypatch.setattr(main, "run_worker", mocked)
    with TestClient(main.app) as client:
        for category in (
            "network",
            "timeout",
            "quota",
            "authentication",
            "structured_output",
        ):
            result = read(
                client, dict(base, objective=category, planner="llm", model=models[0])
            )
            assert result[-1]["category"] == category
            assert "private-secret" not in str(result)
            assert not any("proposal" in e for e in result)
            assert (
                sum(
                    e.get("node") == "plan_experiment" and e["status"] == "running"
                    for e in result
                )
                == 1
            )


def test_limit_and_cleanup(monkeypatch):
    monkeypatch.setattr(main, "run_worker", stalled)
    paths = [url + str(uuid4()) for _ in range(2)]
    before = {p.pid for p in multiprocessing.active_children()}
    with TestClient(main.app) as client, ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(read, client, base, p) for p in paths]
        try:
            for _ in range(200):
                if len(main.active) == 2:
                    break
                time.sleep(0.01)
            assert len(main.active) == 2
            assert client.post(url + str(uuid4()), json=base).status_code == 429
        finally:
            for path in paths:
                client.delete(path)
        assert all(j.result()[-1]["type"] == "cancelled" for j in jobs)
        assert not main.active
        assert {p.pid for p in multiprocessing.active_children()} <= before


def test_metadata_and_redaction(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "redact-this-key")
    path = url + str(uuid4())
    with TestClient(main.app) as client:
        result = read(client, dict(base, objective="redact-this-key wet braking"), path)
        assert "redact-this-key" not in str(result)
        end = result[-1]
        assert (
            end["model"] == "deterministic"
            and end["execution_id"] == path.split("/")[-1]
        )
        assert end["elapsed_ms"] > 0 and end["generated_at"].endswith("+00:00")
        assert (
            "redact-this-key"
            not in client.post(path, json=dict(base, model="redact-this-key")).text
        )
