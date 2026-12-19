"""Allow server-selected Gemini evidence without rewriting any receipts."""

from alembic import op

revision = "f900063"
down_revision = "f900062"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Keep the original trigger binding, snapshot checks and one-time update rule.
    op.execute("""
        CREATE OR REPLACE FUNCTION f9_guard_proposal() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF ((NEW.planner = 'deterministic' AND NEW.model_name IS NULL)
                    OR (NEW.planner = 'gemini' AND NEW.model_name IN
                        ('gemini-3.1-flash-lite', 'gemini-3.5-flash-lite'))) IS NOT TRUE
                   OR NEW.experiment_id IS NOT NULL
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


def downgrade() -> None:
    raise RuntimeError("Retain Gemini proposal evidence. Forward migration required.")
