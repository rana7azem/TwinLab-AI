from datetime import datetime
from typing import Annotated
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

Identifier = Annotated[
    UUID, mapped_column(primary_key=True, server_default=sa.text("gen_random_uuid()"))
]
Timestamp = Annotated[
    datetime, mapped_column(sa.DateTime(timezone=True), server_default=sa.func.now())
]
VERSION_KEY = [
    "experiment_specification_version.experiment_id",
    "experiment_specification_version.specification_version",
]


class User(Base):
    __tablename__ = "app_user"
    __table_args__ = (sa.CheckConstraint("btrim(identity_key) <> ''", name="user_identity"),)

    user_id: Mapped[Identifier]
    identity_key: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[Timestamp]


class Experiment(Base):
    __tablename__ = "experiment"
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["experiment_id", "specification_version"],
            VERSION_KEY,
            name="fk_experiment_current",
            use_alter=True,
            deferrable=True,
            initially="DEFERRED",
        ),
        sa.CheckConstraint("source_experiment_id <> experiment_id", name="experiment_not_self"),
        sa.CheckConstraint(
            "source_type IN ('manual','ai_drafted','red_team_candidate','follow_up')",
            name="experiment_origin",
        ),
        sa.CheckConstraint(
            "source_type <> 'follow_up' OR source_experiment_id IS NOT NULL",
            name="follow_up_source",
        ),
        sa.CheckConstraint("status = 'DRAFT'", name="draft_only"),
        sa.CheckConstraint("updated_at >= created_at", name="experiment_times"),
    )

    experiment_id: Mapped[Identifier]
    created_by: Mapped[UUID] = mapped_column(sa.ForeignKey("app_user.user_id"), index=True)
    source_experiment_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("experiment.experiment_id"), index=True
    )
    source_type: Mapped[str] = mapped_column(server_default="manual")
    status: Mapped[str] = mapped_column(server_default="DRAFT")
    specification_version: Mapped[int] = mapped_column(server_default="1")
    created_at: Mapped[Timestamp]
    updated_at: Mapped[Timestamp]


class AgentProposal(Base):
    __tablename__ = "agent_proposal"

    proposal_id: Mapped[Identifier]
    actor_id: Mapped[UUID] = mapped_column(sa.ForeignKey("app_user.user_id"))
    draft_digest: Mapped[bytes]
    # Only receipts issued before f900062 lack review evidence.
    draft_snapshot: Mapped[dict[str, object] | None] = mapped_column(JSONB(none_as_null=True))
    planner: Mapped[str | None]
    model_name: Mapped[str | None]
    created_at: Mapped[Timestamp]
    experiment_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("experiment.experiment_id"), unique=True
    )


class ExperimentSpecificationVersion(Base):
    __tablename__ = "experiment_specification_version"
    __table_args__ = (
        sa.CheckConstraint("specification_version > 0", name="positive_version"),
        sa.CheckConstraint("schema_version = 'schema:experiment@1'", name="known_schema"),
        sa.CheckConstraint(
            "jsonb_typeof(specification) = 'object' AND specification ? 'objective' "
            "AND jsonb_typeof(specification->'objective') = 'string' "
            "AND specification->>'objective' ~ '[^[:space:]]' "
            "AND specification ? 'scenarios' "
            "AND jsonb_typeof(specification->'scenarios') = 'array'",
            name="snapshot_shape",
        ),
    )

    experiment_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("experiment.experiment_id"), primary_key=True
    )
    specification_version: Mapped[int] = mapped_column(primary_key=True)
    schema_version: Mapped[str]
    specification: Mapped[dict[str, object]] = mapped_column(JSONB)
    specification_definition_hash: Mapped[str] = mapped_column(
        sa.String(64), server_default=sa.FetchedValue()
    )
    actor_id: Mapped[UUID] = mapped_column(sa.ForeignKey("app_user.user_id"), index=True)
    created_at: Mapped[Timestamp]


class Scenario(Base):
    """Position references the exact embedded scenario in an immutable snapshot."""

    __tablename__ = "scenario"
    __table_args__ = (
        sa.ForeignKeyConstraint(["experiment_id", "specification_version"], VERSION_KEY),
        sa.UniqueConstraint("experiment_id", "specification_version", "position"),
        sa.CheckConstraint("position >= 0", name="scenario_position"),
    )

    scenario_id: Mapped[Identifier]
    experiment_id: Mapped[UUID]
    specification_version: Mapped[int]
    position: Mapped[int]
    created_at: Mapped[Timestamp]


class ScenarioInstance(Base):
    __tablename__ = "scenario_instance"
    __table_args__ = (
        sa.UniqueConstraint("scenario_id", "instance_number"),
        sa.CheckConstraint("instance_number > 0", name="instance_positive"),
        sa.CheckConstraint(
            "jsonb_typeof(parameter_values) = 'object' AND parameter_values <> '{}'::jsonb",
            name="instance_parameters",
        ),
    )

    instance_id: Mapped[Identifier]
    scenario_id: Mapped[UUID] = mapped_column(sa.ForeignKey("scenario.scenario_id"))
    instance_number: Mapped[int]
    parameter_values: Mapped[dict[str, object]] = mapped_column(JSONB)


class AuditEvent(Base):
    __tablename__ = "audit_event"
    __table_args__ = (
        sa.ForeignKeyConstraint(["experiment_id", "specification_version"], VERSION_KEY),
        sa.CheckConstraint(
            "(experiment_id IS NULL) = (specification_version IS NULL)", name="audit_scope"
        ),
        sa.CheckConstraint(
            "(actor_type = 'user' AND actor_id IS NOT NULL) OR "
            "(actor_type = 'system' AND actor_id IS NULL)",
            name="audit_actor",
        ),
        sa.CheckConstraint(
            "btrim(event_type) <> '' AND btrim(actor_identity) <> '' "
            "AND jsonb_typeof(event_details) = 'object'",
            name="audit_details",
        ),
        sa.Index("ix_audit_history", "experiment_id", "occurred_at"),
    )

    event_id: Mapped[Identifier]
    experiment_id: Mapped[UUID | None]
    specification_version: Mapped[int | None]
    actor_id: Mapped[UUID | None] = mapped_column(sa.ForeignKey("app_user.user_id"), index=True)
    actor_type: Mapped[str]
    actor_identity: Mapped[str]
    event_type: Mapped[str]
    event_details: Mapped[dict[str, object]] = mapped_column(JSONB)
    occurred_at: Mapped[Timestamp]
