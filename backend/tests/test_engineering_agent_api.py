import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from sqlalchemy import event, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.main import app
from app.modules.agents.engineering_agent import graph
from app.modules.agents.engineering_agent.proposals import ProposalError, generate, map_plans
from app.modules.agents.engineering_agent.schemas import ExperimentDraft
from app.modules.experiments.models import AgentProposal, AuditEvent, Experiment, Scenario
from app.modules.experiments.models import ExperimentSpecificationVersion as Revision

URL = "/api/v1/engineering-agent/draft"
OBJECTIVE = "Compare emergency braking on wet roads at different speeds."
SCHEMA = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts/api/v1/experiment.schema.json").read_bytes()
)


def plan(objective=OBJECTIVE):
    return ExperimentDraft.model_validate(graph.create_experiment_draft(objective)["draft"])


def test_mapping_preserves_discrete_samples_and_multiple_scenarios():
    first = plan()
    second = first.model_copy(deep=True)
    second.scenario.name = "Dry comparison"
    second.scenario.road_surface = "dry"
    second.parameter_ranges["friction_coefficient"] = [0.9]
    draft = map_plans([first, second]).model_dump(mode="json", by_alias=True)
    Draft202012Validator({**SCHEMA, "$ref": "#/$defs/ExperimentDraft"}).validate(draft)
    spec = draft["specification"]
    assert spec["objective"] == OBJECTIVE
    assert spec["executionPlan"] == {"runCount": 9}
    assert spec["evaluationMetrics"] == first.evaluation_metrics
    assert spec["scenarios"][0] == {
        "name": first.scenario.name,
        "environment": "road",
        "roadSurface": "wet",
        "weather": "rain",
        "trafficLevel": "low",
        "parameterDefinition": {"speedKmh": [30, 50, 70], "friction": [0.3, 0.5, 0.7]},
    }
    assert spec["scenarios"][1]["parameterDefinition"]["friction"] == [0.9]
    assert spec["scenarios"][1]["roadSurface"] == "dry"


def test_generic_template_and_unrepresentable_plans():
    proposal = generate("Investigate road behavior")
    assert proposal.validation.valid
    assert proposal.draft.specification.scenarios[0].parameter_definition == {
        "speedKmh": [30, 50, 70]
    }
    with pytest.raises(ProposalError):
        map_plans([])
    with pytest.raises(ProposalError):
        map_plans([plan(), plan("Different objective")])


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"objective": "   "},
        {"objective": None},
        {"objective": 123},
        {"objective": OBJECTIVE, "createdBy": "forged"},
    ],
)
def test_invalid_input(client, monkeypatch, payload):
    monkeypatch.setitem(app.dependency_overrides, get_session, lambda: None)
    result = client.post(URL, json=payload)
    assert result.status_code == 422
    assert OBJECTIVE not in result.text


def assert_empty(engine, settings):
    with Session(engine) as db:
        for model, field in (
            (Experiment, Experiment.created_by),
            (Revision, Revision.actor_id),
            (AuditEvent, AuditEvent.actor_id),
        ):
            assert db.scalar(select(model).where(field == settings.development_engineer_id)) is None


def test_review_accept_and_edit(client, settings, engine):
    preview = client.post(URL, json={"objective": "  " + OBJECTIVE + "  "})
    assert preview.status_code == 200
    assert preview.json()["validation"] == {"valid": True, "errors": []}
    assert "mock_scenario_id" not in preview.text
    assert_empty(engine, settings)
    draft = preview.json()["draft"]
    saved = client.post(
        URL + "/accept",
        json={"proposalId": preview.json()["proposalId"], "accepted": True, "draft": draft},
    )
    assert saved.status_code == 201
    body = saved.json()
    Draft202012Validator(SCHEMA, format_checker=FormatChecker()).validate(body)
    assert body["sourceType"] == "ai_drafted"
    assert body["status"] == "DRAFT"
    assert body["createdBy"] == str(settings.development_engineer_id)
    assert body["specification"] == draft["specification"]
    assert client.get(saved.headers["location"]).json() == body
    assert body in client.get("/api/v1/experiments").json()
    key = UUID(body["id"])
    with Session(engine) as db:
        revision = db.get_one(Revision, (key, 1))
        assert revision.actor_id == settings.development_engineer_id
        assert revision.specification == draft["specification"]
        assert db.scalars(select(Scenario).filter_by(experiment_id=key)).one().position == 0
        events = db.scalars(select(AuditEvent).filter_by(experiment_id=key)).all()
        assert {e.event_type for e in events} == {"SPECIFICATION_RECORDED", "AI_DRAFT_ACCEPTED"}
        assert all(e.specification_version == 1 and e.actor_id == revision.actor_id for e in events)
    draft["specification"]["name"] = "Reviewed"
    updated = client.put(
        saved.headers["location"], json={**draft, "expectedSpecificationVersion": 1}
    )
    assert updated.json()["specificationVersion"] == 2
    assert updated.json()["sourceType"] == "ai_drafted"
    replay = client.post(
        URL + "/accept",
        json={
            "proposalId": preview.json()["proposalId"],
            "draft": preview.json()["draft"],
            "accepted": True,
        },
    )
    assert replay.status_code == 200
    assert replay.json() == updated.json()
    manual = client.post("/api/v1/experiments", json=draft)
    assert manual.json()["sourceType"] == "manual"


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        ("exception", "generation_failed"),
        ("invalid", "invalid_agent_output"),
        ("validation", "agent_validation_failed"),
        ("unknown", "unsupported_parameter"),
    ],
)
def test_safe_failures_never_write(client, settings, engine, monkeypatch, failure, code):
    result = graph.create_experiment_draft(OBJECTIVE)

    def fail(objective):
        if failure == "exception":
            raise RuntimeError("private " + objective)
        if failure == "validation":
            result["validation"] = {"valid": False, "errors": ["private " + objective]}
        if failure == "invalid":
            result["draft"]["number_of_runs"] = 0
        if failure == "unknown":
            result["draft"]["parameter_ranges"]["private"] = [1]
        return result

    monkeypatch.setattr(graph, "create_experiment_draft", fail)
    response = client.post(URL, json={"objective": OBJECTIVE})
    assert response.status_code == (502 if failure == "exception" else 422)
    assert response.json()["detail"]["code"] == code
    assert "private" not in response.text and OBJECTIVE not in response.text
    with Session(engine) as db:
        assert (
            db.scalar(select(AgentProposal).filter_by(actor_id=settings.development_engineer_id))
            is None
        )
    assert_empty(engine, settings)


def test_no_implicit_acceptance_or_forged_metadata(client, settings, engine):
    preview = client.post(URL, json={"objective": OBJECTIVE})
    draft = preview.json()["draft"]
    for fields in [
        {},
        {"accepted": False},
        {"accepted": 1},
        {"accepted": True, "actorId": "forged"},
        {"accepted": True, "sourceType": "manual"},
    ]:
        assert (
            client.post(
                URL + "/accept",
                json={"proposalId": preview.json()["proposalId"], "draft": draft, **fields},
            ).status_code
            == 422
        )
    draft["specification"]["executionPlan"]["runCount"] = 10
    assert (
        client.post(
            URL + "/accept",
            json={"proposalId": preview.json()["proposalId"], "draft": draft, "accepted": True},
        ).status_code
        == 409
    )
    assert_empty(engine, settings)


def test_non_development_rejected_before_generation(client, settings, engine, monkeypatch):
    settings.app_env = "production"
    monkeypatch.setattr(graph, "create_experiment_draft", lambda _: pytest.fail("graph invoked"))
    assert client.post(URL, json={"objective": OBJECTIVE}).status_code == 503
    assert_empty(engine, settings)


@pytest.mark.parametrize(
    "objective",
    [
        "Test braking in a dry drivetrain.",
        "Train dynamics under braking",
        "Brake on dry terrain",
        "Measure rainfall",
        "Wet steering response",
        "Check braking near wetlands",
        "Rainy day bracket test",
    ],
)
def test_unrelated_words_are_not_wet_braking(objective):
    assert plan(objective).scenario.weather == "clear"


@pytest.mark.parametrize(
    "objective",
    [
        "Wet-road braking",
        "RAINY-road brake test",
        "Apply brakes in rain",
        "Brake while raining",
        "Test braking during rainfall",
    ],
)
def test_wet_braking(objective):
    assert plan(objective).scenario.weather == "rain"


def review(client, objective=OBJECTIVE):
    result = client.post(URL, json={"objective": objective}).json()
    return {"proposalId": result["proposalId"], "draft": result["draft"], "accepted": True}


def test_exact_review_binding(client, settings, engine):
    original = review(client)
    other = review(client, "Wet-road braking for a different vehicle")
    for payload in [
        {**original, "proposalId": str(uuid4())},
        {**original, "draft": other["draft"]},
        {**original, "proposalId": other["proposalId"]},
    ]:
        assert client.post(URL + "/accept", json=payload).status_code == 409
    original.pop("proposalId")
    assert client.post(URL + "/accept", json=original).status_code == 422
    assert_empty(engine, settings)


def test_other_actor_cannot_accept(client, settings, engine):
    from app.modules.experiments.models import User

    payload = review(client)
    with Session(engine) as db, db.begin():
        user = User(identity_key=f"api-test:{uuid4()}")
        db.add(user)
        db.flush()
        settings.development_engineer_id = user.user_id
    assert client.post(URL + "/accept", json=payload).status_code == 409
    assert_empty(engine, settings)


@pytest.mark.parametrize("parallel", [False, True])
def test_accept_exactly_once(client, settings, engine, parallel):
    payload = review(client)
    barrier = Barrier(2, timeout=10)

    def submit(_):
        if parallel:
            barrier.wait()
        return client.post(URL + "/accept", json=payload)

    with ThreadPoolExecutor(max_workers=2 if parallel else 1) as pool:
        responses = list(pool.map(submit, range(2)))
    assert sorted(r.status_code for r in responses) == [200, 201]
    first, second = responses
    assert first.json() == second.json()
    assert first.headers["location"] == second.headers["location"]
    with Session(engine) as db:
        actor = settings.development_engineer_id
        assert db.scalars(
            select(Experiment).filter_by(created_by=actor)
        ).one().experiment_id == UUID(first.json()["id"])
        assert (
            db.scalars(select(Revision).filter_by(actor_id=actor)).one().specification_version == 1
        )
        assert sorted(
            e.event_type for e in db.scalars(select(AuditEvent).filter_by(actor_id=actor))
        ) == ["AI_DRAFT_ACCEPTED", "SPECIFICATION_RECORDED"]


def test_expired_review(client, settings, engine):
    def backdate(_mapper, _connection, proposal):
        proposal.created_at = datetime.now(UTC) - timedelta(minutes=31)

    event.listen(AgentProposal, "before_insert", backdate)
    try:
        payload = review(client)
    finally:
        event.remove(AgentProposal, "before_insert", backdate)
    assert client.post(URL + "/accept", json=payload).status_code == 409
    assert_empty(engine, settings)


def test_accept_only_reviewed_snapshot(client, settings, engine, monkeypatch):
    payload = review(client)
    key = UUID(payload["proposalId"])
    with Session(engine) as db:
        receipt = db.get_one(AgentProposal, key)
        assert receipt.draft_snapshot == payload["draft"]
        assert receipt.planner == "deterministic"
        assert receipt.model_name is None
        assert receipt.experiment_id is None

    def forbidden(*args, **kwargs):
        pytest.fail("Acceptance must not generate a proposal")

    monkeypatch.setattr(graph, "create_experiment_draft", forbidden)
    monkeypatch.setattr("app.api.v1.endpoints.engineering_agent.generate", forbidden)
    for field in ("objective", "parameters", "metrics", "runs"):
        changed = deepcopy(payload)
        spec = changed["draft"]["specification"]
        if field == "objective":
            spec["objective"] += " again"
        elif field == "parameters":
            spec["scenarios"][0]["parameterDefinition"]["speedKmh"][0] += 1
        elif field == "metrics":
            spec["evaluationMetrics"].append("extra")
        else:
            spec["executionPlan"]["runCount"] += 1
        assert client.post(URL + "/accept", json=changed).status_code == 409
    assert_empty(engine, settings)
    saved = client.post(URL + "/accept", json=payload)
    assert saved.status_code == 201
    assert client.post(URL + "/accept", json=payload).status_code == 200
    with Session(engine) as db:
        receipt = db.get_one(AgentProposal, key)
        assert receipt.experiment_id == UUID(saved.json()["id"])
        revision = db.get_one(Revision, (receipt.experiment_id, 1))
        assert (
            receipt.draft_snapshot == payload["draft"] == {"specification": revision.specification}
        )


def test_late_audit_failure_rolls_back_acceptance(client, settings, engine):
    payload = review(client)

    def fail_audit(_mapper, _connection, audit):
        if audit.event_type == "AI_DRAFT_ACCEPTED":
            raise SQLAlchemyError("injected failure after revision publication")

    event.listen(AuditEvent, "before_insert", fail_audit)
    try:
        assert client.post(URL + "/accept", json=payload).status_code == 503
    finally:
        event.remove(AuditEvent, "before_insert", fail_audit)
    assert_empty(engine, settings)
    with Session(engine) as db:
        assert db.get_one(AgentProposal, UUID(payload["proposalId"])).experiment_id is None
    assert client.post(URL + "/accept", json=payload).status_code == 201
