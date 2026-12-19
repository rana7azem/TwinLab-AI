"""Draft operations. Each call owns one transaction on a request-scoped Session."""

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Literal, get_args
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.api.v1.experiments import ExperimentDraft, ExperimentResponse, ReplaceExperimentDraft
from app.core.config import GeminiModel, Settings
from app.modules.experiments.identity import development_engineer
from app.modules.experiments.models import AgentProposal, AuditEvent, Experiment, User
from app.modules.experiments.models import ExperimentSpecificationVersion as Revision


class ProposalChanged(Exception):
    pass


def _digest(draft: ExperimentDraft) -> bytes:
    data = draft.model_dump(mode="json", by_alias=True)
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode()).digest()


def _reviewed_draft(receipt: AgentProposal) -> ExperimentDraft | None:
    """Legacy receipts can authorize replay only. Never infer their original content."""
    if receipt.draft_snapshot is None and receipt.planner is None and receipt.model_name is None:
        return None
    if not (
        (receipt.planner == "deterministic" and receipt.model_name is None)
        or (receipt.planner == "gemini" and receipt.model_name in get_args(GeminiModel))
    ):
        raise ProposalChanged
    try:
        reviewed = ExperimentDraft.model_validate(receipt.draft_snapshot)
    except ValidationError as exc:
        raise ProposalChanged from exc
    if _digest(reviewed) != receipt.draft_digest:
        raise ProposalChanged
    return reviewed


class IdentityUnavailable(Exception):
    pass


class ExperimentNotFound(Exception):
    pass


class VersionConflict(Exception):
    def __init__(self, requested: int, current: int):
        self.requested = requested
        self.current = current


def _utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _response(exp: Experiment, revision: Revision) -> ExperimentResponse:
    source = exp.source_experiment_id
    return ExperimentResponse.model_validate(
        {
            "id": str(exp.experiment_id),
            "createdBy": str(exp.created_by),
            "sourceType": exp.source_type,
            "sourceExperimentId": str(source) if source else None,
            "status": exp.status,
            "failureCategory": None,
            "createdAt": _utc(exp.created_at),
            "updatedAt": _utc(exp.updated_at),
            "specificationVersion": revision.specification_version,
            "schemaVersion": revision.schema_version,
            "specification": revision.specification,
        }
    )


_CURRENT = select(Experiment, Revision).join(
    Revision,
    and_(
        Experiment.experiment_id == Revision.experiment_id,
        Experiment.specification_version == Revision.specification_version,
    ),
)


class ExperimentService:
    def __init__(self, session: Session, settings: Settings):
        self.session = session
        self.settings = settings

    @contextmanager
    def _transaction(self) -> Iterator[User]:
        with self.session.begin():
            try:
                actor = development_engineer(self.session, self.settings)
            except (RuntimeError, LookupError) as exc:
                raise IdentityUnavailable from exc
            yield actor

    def _append(
        self, exp: Experiment, actor: User, number: int, content: dict[str, object]
    ) -> ExperimentResponse:
        revision = Revision(
            experiment_id=exp.experiment_id,
            specification_version=number,
            schema_version="schema:experiment@1",
            actor_id=actor.user_id,
            specification=content,
        )
        self.session.add(revision)
        self.session.flush()
        # PostgreSQL publishes the snapshot, advances the parent and records the audit event.
        self.session.refresh(exp)
        return _response(exp, revision)

    def require_engineer(self) -> None:
        """Resolve identity before running the graph without holding a transaction open."""
        with self._transaction():
            pass

    def register_proposal(self, draft: ExperimentDraft, *, model_name: str | None = None) -> UUID:
        if model_name is not None and model_name not in get_args(GeminiModel):
            raise ValueError("Unsupported Gemini model")
        with self._transaction() as actor:
            snapshot = draft.model_dump(mode="json", by_alias=True)
            reviewed = ExperimentDraft.model_validate(snapshot)
            receipt = AgentProposal(
                actor_id=actor.user_id,
                draft_snapshot=snapshot,
                draft_digest=_digest(reviewed),
                planner="gemini" if model_name is not None else "deterministic",
                model_name=model_name,
            )
            self.session.add(receipt)
            self.session.flush()
            return receipt.proposal_id

    def accept_proposal(
        self,
        proposal_id: UUID,
        draft: ExperimentDraft,
    ) -> tuple[ExperimentResponse, bool]:
        with self._transaction() as actor:
            receipt = self.session.get(
                AgentProposal, proposal_id, with_for_update=True, populate_existing=True
            )
            if (
                receipt is None
                or receipt.actor_id != actor.user_id
                or receipt.draft_digest != _digest(draft)
            ):
                raise ProposalChanged
            reviewed = _reviewed_draft(receipt)
            # Authorized replays survive expiry and never overwrite subsequent Studio edits.
            if receipt.experiment_id is not None:
                row = self.session.execute(
                    _CURRENT.where(Experiment.experiment_id == receipt.experiment_id)
                ).one()
                return _response(*row), False
            if reviewed is None or reviewed != draft:
                raise ProposalChanged
            now = self.session.execute(select(func.clock_timestamp())).scalar_one()
            if now >= receipt.created_at + timedelta(minutes=30):
                raise ProposalChanged
            created = self._create(actor, reviewed, "ai_drafted")
            receipt.experiment_id = UUID(created.id)
            return created, True

    def create(self, draft: ExperimentDraft) -> ExperimentResponse:
        with self._transaction() as actor:
            return self._create(actor, draft, "manual")

    def _create(
        self, actor: User, draft: ExperimentDraft, source_type: Literal["manual", "ai_drafted"]
    ) -> ExperimentResponse:
        exp = Experiment(created_by=actor.user_id, source_type=source_type)
        self.session.add(exp)
        self.session.flush()
        created = self._append(
            exp, actor, 1, draft.specification.model_dump(mode="json", by_alias=True)
        )
        if source_type == "ai_drafted":
            self.session.add(
                AuditEvent(
                    experiment_id=exp.experiment_id,
                    specification_version=1,
                    actor_type="user",
                    actor_id=actor.user_id,
                    actor_identity=actor.identity_key,
                    event_type="AI_DRAFT_ACCEPTED",
                    event_details={"sourceType": source_type, "generator": "engineering_agent"},
                )
            )
        return created

    def list_current(self, limit: int, offset: int) -> list[ExperimentResponse]:
        with self._transaction():
            query = _CURRENT.order_by(Experiment.created_at.desc(), Experiment.experiment_id.desc())
            return [
                _response(exp, rev)
                for exp, rev in self.session.execute(query.limit(limit).offset(offset))
            ]

    def get(self, experiment_id: UUID) -> ExperimentResponse:
        with self._transaction():
            row = self.session.execute(
                _CURRENT.where(Experiment.experiment_id == experiment_id)
            ).one_or_none()
            if row is None:
                raise ExperimentNotFound
            return _response(*row)

    def replace(self, experiment_id: UUID, draft: ReplaceExperimentDraft) -> ExperimentResponse:
        with self._transaction() as actor:
            # Lock only this parent. A waiting writer sees the committed version at READ COMMITTED.
            exp = self.session.get(Experiment, experiment_id, with_for_update=True)
            if exp is None:
                raise ExperimentNotFound
            expected = draft.expected_specification_version
            if expected != exp.specification_version:
                raise VersionConflict(expected, exp.specification_version)

            content = draft.specification.model_dump(mode="json", by_alias=True)
            current = self.session.get_one(Revision, (experiment_id, expected))
            if current.specification == content:
                return _response(exp, current)
            return self._append(exp, actor, expected + 1, content)
