from contextlib import nullcontext
from datetime import UTC, datetime
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.experiments import experiment_service
from app.api.v1.experiments import ExperimentDraft
from app.core.config import Settings, get_settings
from app.main import app
from app.modules.agents.engineering_agent import llm_planner
from app.modules.experiments.models import AgentProposal
from app.modules.experiments.service import ExperimentService

URL = "/api/v1/engineering-agent/draft"
OBJECTIVE = "Compare visibility at 20 and 40 metres over seven runs."
REQUEST = {"objective": OBJECTIVE, "planner": "gemini"}
MODEL = "gemini-3.1-flash-lite"
KEY = SecretStr("mock-provider-credential")


@pytest.fixture
def provider(monkeypatch):
    factory = Mock()
    monkeypatch.setattr(llm_planner, "ChatGoogleGenerativeAI", factory)
    invoke = factory.return_value.with_structured_output.return_value.invoke
    invoke.return_value = {
        "scenario": {
            "name": "Reduced visibility",
            "environment": "road",
            "road_surface": "wet",
            "weather": "fog",
            "traffic_level": "low",
        },
        "evaluation_metrics": ["collision"],
        "parameter_ranges": [{"name": "visibility_distance_m", "values": [40, 20, 20]}],
        "number_of_runs": 7,
    }
    return factory, invoke


@pytest.fixture
def offline(monkeypatch):
    session = Mock(spec=Session)
    settings = Settings(
        _env_file=None, f9_gemini_enabled=True, google_api_key=KEY, f9_gemini_model=MODEL
    )
    service = ExperimentService(session, settings)
    actor = Mock(user_id=uuid4())
    monkeypatch.setattr(service, "_transaction", lambda: nullcontext(actor))

    def flush():
        receipt = session.add.call_args.args[0]
        receipt.proposal_id = uuid4()
        receipt.created_at = datetime.now(UTC)
        session.get.return_value = receipt
        session.execute.return_value.scalar_one.return_value = receipt.created_at

    session.flush.side_effect = flush
    monkeypatch.setitem(app.dependency_overrides, experiment_service, lambda: service)
    return service


@pytest.mark.parametrize("extra", [{}, {"planner": "deterministic"}])
def test_existing_client(client, offline, provider, extra):
    response = client.post(URL, json={"objective": OBJECTIVE, **extra})
    assert response.status_code == 200
    body = response.json()
    assert body["planner"] == "deterministic" and body["model"] is None
    assert body["proposalId"] and body["validation"]["valid"]
    assert body["draft"]["specification"]["objective"] == OBJECTIVE
    provider[0].assert_not_called()


@pytest.mark.parametrize("extra", [{"planner": "auto"}, {"model": MODEL}, {"modelName": "forged"}])
def test_reject_selection(client, offline, provider, extra):
    assert client.post(URL, json={**REQUEST, **extra}).status_code == 422
    provider[0].assert_not_called()
    offline.session.add.assert_not_called()


@pytest.mark.parametrize(
    "enabled,key,status",
    [(False, KEY, "disabled"), (True, None, "credentials_missing"), (True, KEY, "available")],
)
def test_capabilities(client, monkeypatch, provider, enabled, key, status):
    settings = Settings(
        _env_file=None, f9_gemini_enabled=enabled, google_api_key=key, f9_gemini_model=MODEL
    )
    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: settings)
    response = client.get("/api/v1/engineering-agent/capabilities")
    assert response.status_code == 200
    assert response.json() == {"gemini": status, "model": MODEL}
    provider[0].assert_not_called()


def test_server_config():
    assert Settings.model_fields["f9_gemini_enabled"].default is False
    assert Settings.model_fields["f9_gemini_model"].default == MODEL
    with pytest.raises(ValidationError):
        Settings(_env_file=None, f9_gemini_model="other")


@pytest.mark.parametrize(
    "enabled,code", [(False, "gemini_disabled"), (True, "gemini_credentials_missing")]
)
def test_unavailable(client, offline, provider, enabled, code):
    offline.settings.f9_gemini_enabled = enabled
    offline.settings.google_api_key = None
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 503 and response.json()["detail"]["code"] == code
    provider[0].assert_not_called()
    offline.session.add.assert_not_called()


@pytest.mark.parametrize("model", [MODEL, "gemini-3.5-flash-lite"])
def test_generation_and_offline_acceptance(client, offline, provider, monkeypatch, model):
    factory, invoke = provider
    offline.settings.f9_gemini_model = model
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 200
    body = response.json()
    assert body["validation"] == {"valid": True, "errors": []}
    assert body["planner"] == "gemini" and body["model"] == model
    assert KEY.get_secret_value() not in response.text
    spec = body["draft"]["specification"]
    assert spec["objective"] == OBJECTIVE and spec["executionPlan"] == {"runCount": 7}
    assert spec["scenarios"][0]["parameterDefinition"] == {"visibilityMeters": [40, 20, 20]}
    factory.assert_called_once_with(
        model=model, api_key=KEY, vertexai=False, timeout=30, max_retries=0
    )
    messages = invoke.call_args.args[0]
    assert "visibilityMeters (m)" in messages[0][1] and messages[1] == ("human", OBJECTIVE)
    receipt = offline.session.get.return_value
    assert receipt.planner == "gemini" and receipt.model_name == model
    assert receipt.draft_snapshot == body["draft"]
    offline.settings.f9_gemini_enabled = False
    offline.settings.google_api_key = None
    created = Mock(id=str(uuid4()))
    create = Mock(return_value=created)
    monkeypatch.setattr(offline, "_create", create)
    draft = ExperimentDraft.model_validate(body["draft"])
    assert offline.accept_proposal(receipt.proposal_id, draft) == (created, True)
    assert create.call_args.args[1] == draft
    offline.session.execute.return_value.one.return_value = (Mock(), Mock())
    monkeypatch.setattr("app.modules.experiments.service._response", lambda *_: created)
    assert offline.accept_proposal(receipt.proposal_id, draft) == (created, False)
    create.assert_called_once()
    invoke.assert_called_once()


@pytest.mark.parametrize(
    "failure,status,code",
    [
        ("timeout", 504, "generation_timeout"),
        ("provider", 502, "generation_failed"),
        ("extra", 422, "invalid_agent_output"),
        ("echo", 502, "generation_failed"),
        ("invalid", 422, "invalid_agent_output"),
        ("unknown", 422, "unsupported_parameter"),
        ("sensor_noise_level", 422, "unsupported_parameter"),
        ("visibility_m", 422, "duplicate_parameter"),
        ("visibility_distance_m", 422, "duplicate_parameter"),
    ],
)
def test_fail_closed(client, offline, provider, failure, status, code):
    invoke = provider[1]
    data = invoke.return_value
    if failure in ("timeout", "provider"):
        error = TimeoutError if failure == "timeout" else RuntimeError
        invoke.side_effect = error("private reasoning " + KEY.get_secret_value())
    elif failure == "extra":
        data["reasoning"] = "private reasoning"
    elif failure == "echo":
        data["scenario"]["name"] = KEY.get_secret_value()
    elif failure == "invalid":
        data["number_of_runs"] = "7"
    else:
        data["parameter_ranges"].append({"name": failure, "values": [1]})
    response = client.post(URL, json=REQUEST)
    assert response.status_code == status and response.json()["detail"]["code"] == code
    assert KEY.get_secret_value() not in response.text and "private" not in response.text
    offline.session.add.assert_not_called()
    invoke.assert_called_once()


def test_postgres_review_replay(client, settings, engine, provider, monkeypatch):
    settings.f9_gemini_enabled = True
    settings.google_api_key = KEY
    settings.f9_gemini_model = MODEL
    original = ExperimentService.require_engineer

    def observe(service):
        original(service)

        def generate(messages):
            assert not service.session.in_transaction()
            return provider[1].return_value

        provider[1].side_effect = generate

    monkeypatch.setattr(ExperimentService, "require_engineer", observe)
    preview = client.post(URL, json=REQUEST)
    assert preview.status_code == 200
    body = preview.json()
    key = UUID(body["proposalId"])
    with Session(engine) as db:
        with db.begin():
            receipt = db.get_one(AgentProposal, key)
            assert (receipt.planner, receipt.model_name) == ("gemini", MODEL)
            assert receipt.draft_snapshot == body["draft"]
        with pytest.raises(IntegrityError), db.begin():
            db.get_one(AgentProposal, key).model_name = "gemini-3.5-flash-lite"
    settings.google_api_key = None
    settings.f9_gemini_enabled = False
    request = {"accepted": True, "proposalId": str(key), "draft": body["draft"]}
    saved = client.post(URL + "/accept", json=request)
    assert saved.status_code == 201
    assert saved.json()["specification"] == body["draft"]["specification"]
    replay = client.post(URL + "/accept", json=request)
    assert replay.status_code == 200 and replay.json() == saved.json()
    provider[1].assert_called_once()
