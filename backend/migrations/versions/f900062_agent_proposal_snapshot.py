"""Store the canonical reviewed draft and protect proposal evidence."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "f900062"
down_revision = "f900061"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Existing receipts cannot be backfilled from a digest or a later Studio revision.
    op.add_column("agent_proposal", sa.Column("draft_snapshot", JSONB()))
    op.add_column("agent_proposal", sa.Column("planner", sa.String()))
    op.add_column("agent_proposal", sa.Column("model_name", sa.String()))

    # Enforce new-write requirements without invalidating pre-migration receipts.
    # Full Experiment v1 validation and digest verification belong to the service.
    op.execute("""
        CREATE FUNCTION f9_guard_proposal() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.planner IS DISTINCT FROM 'deterministic'
                   OR NEW.model_name IS NOT NULL OR NEW.experiment_id IS NOT NULL
                   OR octet_length(NEW.draft_digest) <> 32
                   OR jsonb_typeof(NEW.draft_snapshot->'specification')
                       IS DISTINCT FROM 'object'
                   OR jsonb_typeof(NEW.draft_snapshot#>'{specification,objective}')
                       IS DISTINCT FROM 'string'
                   OR jsonb_typeof(NEW.draft_snapshot#>'{specification,scenarios}')
                       IS DISTINCT FROM 'array' THEN
                    RAISE EXCEPTION 'Invalid proposal evidence' USING ERRCODE = '23514';
                END IF;
            ELSIF OLD.draft_snapshot IS NULL OR OLD.experiment_id IS NOT NULL
                  OR NEW.experiment_id IS NULL
                  OR (to_jsonb(NEW) - 'experiment_id') IS DISTINCT FROM
                     (to_jsonb(OLD) - 'experiment_id') THEN
                RAISE EXCEPTION 'Immutable proposal evidence' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END $$""")
    op.execute("""
        CREATE TRIGGER guard_proposal BEFORE INSERT OR UPDATE ON agent_proposal
        FOR EACH ROW EXECUTE FUNCTION f9_guard_proposal()""")
    op.execute("""
        CREATE TRIGGER retain_proposal BEFORE DELETE OR TRUNCATE ON agent_proposal
        FOR EACH STATEMENT EXECUTE FUNCTION f9_immutable()""")


def downgrade() -> None:
    raise RuntimeError("Retain immutable reviewed proposals. Forward migration required.")
