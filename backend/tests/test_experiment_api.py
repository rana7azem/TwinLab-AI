"""Opt-in HTTP tests. Real commits use unique actors in the guarded test database."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.main import app
from app.modules.experiments import service
from app.modules.experiments.models import (
    AuditEvent,
    Experiment,
    Scenario,
    User,
)
from app.modules.experiments.models import ExperimentSpecificationVersion as Revision

BASE = "/api/v1/experiments"
CONTRACT = Path(__file__).resolve().parents[2] / "contracts/api/v1"
SCHEMA = Draft202012Validator(
    json.loads((CONTRACT / "experiment.schema.json").read_bytes()), format_checker=FormatChecker()
)
BASIC = json.loads((CONTRACT / "fixtures/experiment/valid/create-basic.json").read_bytes())
WET = json.loads((CONTRACT / "fixtures/experiment/valid/create-wet-road.json").read_bytes())


@pytest.fixture
def settings(engine, monkeypatch):
    with Session(engine) as db, db.begin():
        actor = User(identity_key=f"api-test:{uuid4()}")
        db.add(actor)
        db.flush()
        config = Settings(app_env="development", development_engineer_id=actor.user_id)
    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: config)
    return config


def create(client):
    result = client.post(BASE, json=BASIC)
    assert result.status_code == 201, result.text
    body = result.json()
    SCHEMA.validate(body)
    assert result.headers["location"] == f"{BASE}/{body['id']}"
    return result.headers["location"], body


def test_create_replace_history_and_conflict(client, settings, engine):
    path, first = create(client)
    assert first["createdBy"] == str(settings.development_engineer_id)
    assert first["status"] == "DRAFT" and first["specificationVersion"] == 1
    assert first["sourceType"] == "manual"
    assert first["createdAt"] == first["updatedAt"]
    assert first["specification"] == BASIC["specification"]
    assert client.get(path).json() == first

    update = {"expectedSpecificationVersion": 1, **WET}
    result = client.put(path, json=update)
    assert result.status_code == 200
    second = result.json()
    SCHEMA.validate(second)
    assert second["createdAt"] == first["createdAt"]
    assert second["specificationVersion"] == 2
    assert second["specification"] == WET["specification"]
    assert client.get(path).json() == second
    stale = client.put(path, json=update)
    assert stale.status_code == 409
    assert stale.json()["detail"] == {
        "code": "version_conflict",
        "requestedVersion": 1,
        "currentVersion": 2,
    }
    assert client.put(path, json={**update, "expectedSpecificationVersion": 2}).json() == second

    key = UUID(first["id"])
    with Session(engine) as db:
        assert db.get_one(Revision, (key, 1)).specification == first["specification"]
        assert db.get_one(Revision, (key, 2)).specification == second["specification"]
        assert db.get(Revision, (key, 3)) is None
        events = db.scalars(
            select(AuditEvent)
            .filter_by(experiment_id=key)
            .order_by(AuditEvent.specification_version)
        ).all()
        assert [event.specification_version for event in events] == [1, 2]
        assert all(event.actor_id == settings.development_engineer_id for event in events)
        assert (
            db.scalars(select(Scenario).filter_by(experiment_id=key)).one().specification_version
            == 2
        )


def test_pagination(client, settings):
    _, first = create(client)
    path, second = create(client)
    latest = client.put(path, json={"expectedSpecificationVersion": 1, **WET}).json()
    assert latest["id"] == second["id"]
    assert client.get(BASE, params={"limit": 1}).json() == [latest]
    assert client.get(BASE, params={"limit": 1, "offset": 1}).json() == [first]
    for query in ("limit=0", "limit=101", "offset=-1"):
        assert client.get(f"{BASE}?{query}").status_code == 422


def test_missing_experiment(client, settings):
    path = f"{BASE}/{uuid4()}"
    assert client.get(path).status_code == 404
    assert client.put(path, json={"expectedSpecificationVersion": 1, **BASIC}).status_code == 404


def test_invalid_requests(client, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_session, lambda: None)
    path = f"{BASE}/{uuid4()}"
    assert client.get(f"{BASE}/exp-demo").status_code == 422
    for payload in (
        {**BASIC, "createdBy": str(uuid4())},
        {**BASIC, "status": "QUEUED"},
        {**BASIC, "id": str(uuid4())},
        {**BASIC, "specificationVersion": 2},
        {"specification": {"objective": "secret-input", "scenarios": [], "name": None}},
    ):
        response = client.post(BASE, json=payload)
        assert response.status_code == 422
        assert response.json()["status"] == "validation_error"
        assert "secret-input" not in response.text
    for version in (0, None, True, "1"):
        assert (
            client.put(path, json={**BASIC, "expectedSpecificationVersion": version}).status_code
            == 422
        )


def test_unavailable_session(client, monkeypatch):
    def unavailable():
        raise RuntimeError("private connection information")

    monkeypatch.setattr("app.core.database.get_engine", unavailable)
    result = client.get(BASE)
    assert result.status_code == 503
    assert result.json()["detail"] == {"code": "database_unavailable"}


def test_openapi_operations(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths[BASE]) == {"get", "post"}
    assert set(paths[BASE + "/{id}"]) == {"get", "put"}
    assert "409" in paths[BASE + "/{id}"]["put"]["responses"]


@pytest.mark.parametrize("mode", ["missing", "unknown", "production"])
def test_identity_restrictions(client, settings, mode):
    if mode == "production":
        settings.app_env = "production"
    else:
        settings.development_engineer_id = None if mode == "missing" else uuid4()
    for result in (client.post(BASE, json=BASIC), client.get(BASE)):
        assert result.status_code == 503
        assert result.json()["detail"]["code"] == "development_identity_unavailable"


def test_storage_error_rolls_back_after_trigger(client, settings, engine, monkeypatch):
    path, first = create(client)

    def fail(*args):
        raise SQLAlchemyError("private storage error")

    with monkeypatch.context() as patch:
        patch.setattr(service, "_response", fail)
        for result in (
            client.post(BASE, json=WET),
            client.put(path, json={"expectedSpecificationVersion": 1, **WET}),
        ):
            assert result.status_code == 503
            assert "private" not in result.text
    assert client.get(path).json() == first
    with Session(engine) as db:
        for model, field in (
            (Experiment, Experiment.created_by),
            (Revision, Revision.actor_id),
            (AuditEvent, AuditEvent.actor_id),
        ):
            assert (
                db.scalar(
                    select(func.count())
                    .select_from(model)
                    .where(field == settings.development_engineer_id)
                )
                == 1
            )
        assert not db.scalar(select(Scenario).filter_by(experiment_id=UUID(first["id"])))


def test_two_http_writers(client, settings):
    path, _ = create(client)
    start = Barrier(2, timeout=10)

    def writer(name):
        start.wait()
        return client.put(
            path,
            json={
                "expectedSpecificationVersion": 1,
                "specification": {"objective": name, "scenarios": []},
            },
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(writer, ["A", "B"]))
    assert sorted(r.status_code for r in results) == [200, 409]
    winner = next(r.json() for r in results if r.status_code == 200)
    assert winner["specificationVersion"] == 2
    assert client.get(path).json() == winner
