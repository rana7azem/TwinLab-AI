"""Draft operations. Each call owns one transaction on a request-scoped Session."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.api.v1.experiments import ExperimentDraft, ExperimentResponse, ReplaceExperimentDraft
from app.core.config import Settings
from app.modules.experiments.identity import development_engineer
from app.modules.experiments.models import Experiment, User
from app.modules.experiments.models import ExperimentSpecificationVersion as Revision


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

    def create(self, draft: ExperimentDraft) -> ExperimentResponse:
        with self._transaction() as actor:
            exp = Experiment(created_by=actor.user_id)
            self.session.add(exp)
            self.session.flush()
            return self._append(
                exp, actor, 1, draft.specification.model_dump(mode="json", by_alias=True)
            )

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
