"""Offline service regressions and an opt-in PostgreSQL upgrade rehearsal."""

from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import verify_test_database
from app.modules.agents.engineering_agent import graph
from app.modules.agents.engineering_agent.proposals import generate
from app.modules.experiments.models import AgentProposal
from app.modules.experiments.service import ExperimentService, ProposalChanged, _digest


@pytest.fixture
def issuance(monkeypatch):
    draft = generate("Wet-road braking").draft
    actor = Mock(user_id=uuid4())
    session = Mock(spec=Session)
    service = ExperimentService(session, Mock())
    monkeypatch.setattr(service, "_transaction", lambda: nullcontext(actor))
    service.register_proposal(draft)
    receipt = session.add.call_args.args[0]
    receipt.proposal_id = uuid4()
    receipt.created_at = datetime.now(UTC)
    session.get.return_value = receipt
    session.execute.return_value.scalar_one.return_value = receipt.created_at
    return service, receipt, draft


def test_snapshot_is_authoritative(issuance, monkeypatch):
    service, receipt, draft = issuance
    monkeypatch.setattr(graph, "create_experiment_draft", lambda *_: pytest.fail("replanned"))
    create = Mock(return_value=Mock(id=str(uuid4())))
    monkeypatch.setattr(service, "_create", create)
    assert receipt.draft_snapshot == draft.model_dump(mode="json", by_alias=True)
    assert receipt.draft_digest == _digest(draft)
    response, first = service.accept_proposal(receipt.proposal_id, draft)
    assert first and receipt.experiment_id == UUID(response.id)
    reviewed = create.call_args.args[1]
    assert reviewed == draft and reviewed is not draft
    assert create.call_args.args[2] == "ai_drafted"


@pytest.mark.parametrize("damage", ["changed", "invalid", "digest", "missing", "legacy"])
def test_damaged_or_unreviewable_receipt(issuance, damage):
    service, receipt, draft = issuance
    if damage == "changed":
        receipt.draft_snapshot["specification"]["objective"] = "Something else"
    elif damage == "invalid":
        receipt.draft_snapshot = {}
    elif damage == "digest":
        receipt.draft_digest = bytes(32)
    else:
        receipt.draft_snapshot = None
        if damage == "legacy":
            receipt.planner = None
    with pytest.raises(ProposalChanged):
        service.accept_proposal(receipt.proposal_id, draft)
    assert receipt.experiment_id is None


@pytest.mark.parametrize("field", ["objective", "parameters", "metrics", "runs"])
def test_modified_review_rejected_before_creation(issuance, field):
    service, receipt, draft = issuance
    spec = draft.specification
    if field == "objective":
        spec.objective += " changed"
    elif field == "parameters":
        spec.scenarios[0].parameter_definition["speedKmh"] = [1.0]
    elif field == "metrics":
        spec.evaluation_metrics = ["other"]
    else:
        spec.execution_plan.run_count += 1
    with pytest.raises(ProposalChanged):
        service.accept_proposal(receipt.proposal_id, draft)
    assert receipt.experiment_id is None


def test_legacy_replay_requires_owner_and_original_digest(issuance, monkeypatch):
    service, receipt, draft = issuance
    receipt.planner = receipt.draft_snapshot = None
    receipt.experiment_id = uuid4()
    receipt.created_at = datetime(2020, 1, 1, tzinfo=UTC)
    current = Mock(id=str(receipt.experiment_id))
    service.session.execute.return_value.one.return_value = (Mock(), Mock())
    monkeypatch.setattr("app.modules.experiments.service._response", lambda *_: current)
    assert service.accept_proposal(receipt.proposal_id, draft) == (current, False)
    with pytest.raises(ProposalChanged):
        service.accept_proposal(receipt.proposal_id, generate("Dry road").draft)
    receipt.actor_id = uuid4()
    with pytest.raises(ProposalChanged):
        service.accept_proposal(receipt.proposal_id, draft)
    service.session.execute.assert_called_once()


def test_proposal_database_guards(engine, settings):
    draft = generate("Wet braking").draft
    with Session(engine) as session:
        key = ExperimentService(session, settings).register_proposal(draft)
        with pytest.raises(IntegrityError), session.begin():
            session.get_one(AgentProposal, key).draft_snapshot = {}
        for planner, model in (
            ("gemini", None),
            ("gemini", "unknown-model"),
            ("deterministic", "gemini-3.1-flash-lite"),
            (None, "gemini-3.1-flash-lite"),
        ):
            with pytest.raises(IntegrityError), session.begin():
                session.add(
                    AgentProposal(
                        actor_id=settings.development_engineer_id,
                        draft_snapshot=draft.model_dump(mode="json", by_alias=True),
                        draft_digest=_digest(draft),
                        planner=planner,
                        model_name=model,
                    )
                )
        with pytest.raises(IntegrityError), session.begin():
            session.add(
                AgentProposal(
                    actor_id=settings.development_engineer_id, draft_digest=_digest(draft)
                )
            )


def test_upgrade_legacy_receipts(engine, settings):
    """Run the receipt migrations in a disposable schema, rolling all DDL back."""
    scripts = ScriptDirectory(str(Path(__file__).resolve().parents[1] / "migrations"))
    draft = generate("Wet braking").draft
    accepted, pending = uuid4(), uuid4()
    actor = settings.development_engineer_id
    schema = "proposal_test_" + uuid4().hex
    with engine.connect() as connection:
        verify_test_database(connection)
        # The outer transaction is never committed. Use the public F9 tables for FKs.
        with Session(connection, join_transaction_mode="create_savepoint") as db:
            service = ExperimentService(db, settings)
            receipt = service.register_proposal(draft)
            experiment, _ = service.accept_proposal(receipt, draft)
        connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
        connection.exec_driver_sql(f'SET LOCAL search_path TO "{schema}", public')
        with Operations.context(MigrationContext.configure(connection)):
            scripts.get_revision("f900061").module.upgrade()
            connection.execute(
                text("""INSERT INTO agent_proposal
                    (proposal_id, actor_id, draft_digest, experiment_id)
                    VALUES (:id, :actor, :digest, :experiment)"""),
                [
                    {"id": key, "actor": actor, "digest": _digest(draft), "experiment": target}
                    for key, target in [(accepted, UUID(experiment.id)), (pending, None)]
                ],
            )
            scripts.get_revision("f900062").module.upgrade()
            with Session(connection, join_transaction_mode="create_savepoint") as db:
                deterministic = ExperimentService(db, settings).register_proposal(draft)
            scripts.get_revision("f900063").module.upgrade()
        with Session(connection, join_transaction_mode="create_savepoint") as db:
            service = ExperimentService(db, settings)
            created, first = service.accept_proposal(deterministic, draft)
            assert first and created.specification == draft.specification
            assert service.accept_proposal(deterministic, draft) == (created, False)
            replay, first = service.accept_proposal(accepted, draft)
            assert not first and replay.id == experiment.id
            with pytest.raises(ProposalChanged):
                service.accept_proposal(pending, draft)
            other = generate("Dry road").draft
            with pytest.raises(ProposalChanged):
                service.accept_proposal(accepted, other)
            assert db.get_one(AgentProposal, accepted).draft_snapshot is None
            assert db.get_one(AgentProposal, pending).experiment_id is None
