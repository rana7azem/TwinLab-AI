"""Opt-in tests on a migrated, dedicated PostgreSQL database. Race test commits rows."""

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.experiments import ExperimentDraft
from app.core.config import Settings
from app.core.database import get_engine, verify_test_database
from app.modules.experiments.identity import development_engineer
from app.modules.experiments.models import (
    AuditEvent,
    Experiment,
    Scenario,
    ScenarioInstance,
    User,
)
from app.modules.experiments.models import ExperimentSpecificationVersion as Revision

FIXTURES = Path(__file__).resolve().parents[2] / "contracts/api/v1/fixtures/experiment/valid"


@pytest.fixture(scope="module")
def engine():
    if os.getenv("TWINLAB_POSTGRES_TESTS") != "1":
        pytest.skip("Set TWINLAB_POSTGRES_TESTS=1 on a dedicated migrated database")
    db = get_engine()
    with db.connect() as connection:
        verify_test_database(connection)
        scripts = ScriptDirectory(str(Path(__file__).resolve().parents[1] / "migrations"))
        if MigrationContext.configure(connection).get_current_heads() != tuple(scripts.get_heads()):
            pytest.fail("Migrate twinlab_test with the test flag enabled before running pytest")
    return db


@pytest.fixture
def session(engine):
    with Session(engine) as db:
        yield db


def snapshot(name="basic"):
    data = (FIXTURES / f"create-{name}.json").read_bytes()
    return ExperimentDraft.model_validate_json(data).specification.model_dump(
        mode="json", by_alias=True
    )


def append(db, exp, number, spec):
    row = Revision(
        experiment_id=exp.experiment_id,
        actor_id=exp.created_by,
        specification_version=number,
        specification=spec,
        schema_version="schema:experiment@1",
    )
    db.add(row)
    db.flush()
    return row


def initial(db):
    actor = User(identity_key=f"test:{uuid4()}")
    db.add(actor)
    db.flush()
    exp = Experiment(created_by=actor.user_id)
    db.add(exp)
    db.flush()
    append(db, exp, 1, snapshot())
    return exp


def test_snapshot_scenario_audit_and_time(session):
    assert session.scalar(sa.text("SHOW timezone")) == "UTC"
    exp = initial(session)
    wet = snapshot("wet-road")
    revision = append(session, exp, 2, wet)
    session.refresh(exp)
    assert exp.specification_version == 2
    assert exp.updated_at >= exp.created_at
    assert exp.created_at.utcoffset() == timedelta(0)
    assert session.get(Revision, (exp.experiment_id, 1)).specification == snapshot()
    scenario = session.scalars(sa.select(Scenario).filter_by(experiment_id=exp.experiment_id)).one()
    assert scenario.specification_version == 2 and scenario.position == 0
    session.add(
        ScenarioInstance(
            scenario_id=scenario.scenario_id, instance_number=1, parameter_values={"speedKmh": 30}
        )
    )
    session.flush()
    events = session.scalars(
        sa.select(AuditEvent)
        .filter_by(experiment_id=exp.experiment_id)
        .order_by(AuditEvent.specification_version)
    ).all()
    assert [e.specification_version for e in events] == [1, 2]
    assert events[-1].actor_id == exp.created_by
    assert events[-1].event_details["hash"] == revision.specification_definition_hash
    source = json.loads((FIXTURES / "create-wet-road.json").read_bytes())["specification"]
    canonical = json.dumps(source, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    assert digest == revision.specification_definition_hash


def test_development_identity(session):
    exp = initial(session)
    settings = Settings(app_env="development", development_engineer_id=exp.created_by)
    assert development_engineer(session, settings).user_id == exp.created_by
    settings.development_engineer_id = uuid4()
    with pytest.raises(LookupError):
        development_engineer(session, settings)
    settings.app_env = "production"
    settings.development_engineer_id = exp.created_by
    with pytest.raises(RuntimeError):
        development_engineer(session, settings)


def test_canonical_hash_inputs(session):
    canonical = sa.text("SELECT f9_canonical(CAST(:doc AS jsonb))")
    expected = '{"a":[3,1.25,0],"b":"é"}'
    for doc in [expected, '{"b":"é", "a":[3.0,1.250,-0.00]}']:
        assert session.scalar(canonical, {"doc": doc}) == expected
    assert session.scalar(canonical, {"doc": '{"a":[1.25,3,0],"b":"é"}'}) != expected


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE experiment_specification_version SET specification = '{}' WHERE experiment_id=:id",
        "DELETE FROM experiment_specification_version WHERE experiment_id=:id",
        "DELETE FROM audit_event WHERE experiment_id=:id",
        "UPDATE experiment SET specification_version=1 WHERE experiment_id=:id",
    ],
)
def test_immutable_history(session, statement):
    exp = initial(session)
    append(session, exp, 2, snapshot("wet-road"))
    with pytest.raises(IntegrityError, match="Append-only|Append a revision"):
        session.execute(sa.text(statement), {"id": exp.experiment_id})


@pytest.mark.parametrize(
    ("number", "name", "code"),
    [
        (1, "wet-road", "23505"),
        (3, "wet-road", "23514"),
        (2, "basic", "23514"),
    ],
)
def test_revision_integrity(session, number, name, code):
    exp = initial(session)
    with pytest.raises(IntegrityError) as error:
        append(session, exp, number, snapshot(name))
    assert error.value.orig.sqlstate == code


def test_rollback(session):
    exp = initial(session)
    key = exp.experiment_id
    session.rollback()
    assert session.get(Experiment, key) is None
    assert session.get(Revision, (key, 1)) is None
    assert not session.scalar(sa.select(AuditEvent).filter_by(experiment_id=key))


def test_no_missing_current_version(session):
    exp = initial(session)
    session.add(Experiment(created_by=exp.created_by))
    session.flush()
    with pytest.raises(IntegrityError, match="fk_experiment_current"):
        session.execute(sa.text("SET CONSTRAINTS ALL IMMEDIATE"))


def test_missing_instance_parent(session):
    session.add(
        ScenarioInstance(scenario_id=uuid4(), instance_number=1, parameter_values={"speedKmh": 30})
    )
    with pytest.raises(IntegrityError) as error:
        session.flush()
    assert error.value.orig.sqlstate == "23503"


def test_invalid_scenario_position(session):
    exp = initial(session)
    session.add(Scenario(experiment_id=exp.experiment_id, specification_version=1, position=0))
    with pytest.raises(IntegrityError, match="Unknown scenario"):
        session.flush()


def test_racing_writers(engine):
    with Session(engine) as db, db.begin():
        key = initial(db).experiment_id
    barrier = Barrier(2, timeout=10)

    def writer(objective):
        try:
            with Session(engine) as db, db.begin():
                db.execute(sa.text("SET LOCAL lock_timeout = '10s'"))
                exp = db.get(Experiment, key)
                expected = exp.specification_version
                barrier.wait()
                append(db, exp, expected + 1, {"objective": objective, "scenarios": []})
            return "committed"
        except IntegrityError as exc:
            return exc.orig.sqlstate

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(writer, ["A", "B"])) == ["23505", "committed"]
    with Session(engine) as db:
        assert db.get(Experiment, key).specification_version == 2
        assert db.get(Revision, (key, 1)).specification == snapshot()
        assert db.get(Revision, (key, 2)).specification["objective"] in {"A", "B"}
        assert len(db.scalars(sa.select(AuditEvent).filter_by(experiment_id=key)).all()) == 2
