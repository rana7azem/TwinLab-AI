"""Bind reviewed agent proposals to a single accepted experiment."""

import sqlalchemy as sa
from alembic import op

revision = "f900061"
down_revision = "f90003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_proposal",
        sa.Column(
            "proposal_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True
        ),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("app_user.user_id"), nullable=False),
        sa.Column("draft_digest", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "experiment_id", sa.Uuid(), sa.ForeignKey("experiment.experiment_id"), unique=True
        ),
    )


def downgrade() -> None:
    raise RuntimeError("Retain proposal bindings to prevent replay. Forward migration required.")
