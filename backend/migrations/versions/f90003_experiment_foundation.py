"""experiment_foundation

Revision ID: f90003
Revises:
Create Date: 2026-12-18 12:01:02.551382
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f90003"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "app_user",
        sa.Column(
            "user_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("identity_key", sa.String(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("btrim(identity_key) <> ''", name="user_identity"),
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("identity_key"),
    )
    op.create_table(
        "experiment",
        sa.Column(
            "experiment_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("source_experiment_id", sa.Uuid(), nullable=True),
        sa.Column("source_type", sa.String(), server_default="manual", nullable=False),
        sa.Column("status", sa.String(), server_default="DRAFT", nullable=False),
        sa.Column("specification_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_type <> 'follow_up' OR source_experiment_id IS NOT NULL",
            name="follow_up_source",
        ),
        sa.CheckConstraint(
            "source_type IN ('manual','ai_drafted','red_team_candidate','follow_up')",
            name="experiment_origin",
        ),
        sa.CheckConstraint("status = 'DRAFT'", name="draft_only"),
        sa.CheckConstraint("source_experiment_id <> experiment_id", name="experiment_not_self"),
        sa.CheckConstraint("updated_at >= created_at", name="experiment_times"),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["app_user.user_id"],
        ),
        sa.ForeignKeyConstraint(
            ["source_experiment_id"],
            ["experiment.experiment_id"],
        ),
        sa.PrimaryKeyConstraint("experiment_id"),
    )
    op.create_index(op.f("ix_experiment_created_by"), "experiment", ["created_by"], unique=False)
    op.create_index(
        op.f("ix_experiment_source_experiment_id"),
        "experiment",
        ["source_experiment_id"],
        unique=False,
    )
    op.create_table(
        "experiment_specification_version",
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("specification_version", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.String(), nullable=False),
        sa.Column("specification", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "specification_definition_hash",
            sa.String(length=64),
            server_default=sa.FetchedValue(),
            nullable=False,
        ),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(specification) = 'object' AND specification ? 'objective' "
            "AND jsonb_typeof(specification->'objective') = 'string' "
            "AND specification->>'objective' ~ '[^[:space:]]' "
            "AND specification ? 'scenarios' "
            "AND jsonb_typeof(specification->'scenarios') = 'array'",
            name="snapshot_shape",
        ),
        sa.CheckConstraint("schema_version = 'schema:experiment@1'", name="known_schema"),
        sa.CheckConstraint("specification_version > 0", name="positive_version"),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["app_user.user_id"],
        ),
        sa.ForeignKeyConstraint(
            ["experiment_id"],
            ["experiment.experiment_id"],
        ),
        sa.PrimaryKeyConstraint("experiment_id", "specification_version"),
    )
    op.create_index(
        op.f("ix_experiment_specification_version_actor_id"),
        "experiment_specification_version",
        ["actor_id"],
        unique=False,
    )
    op.create_table(
        "audit_event",
        sa.Column(
            "event_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("experiment_id", sa.Uuid(), nullable=True),
        sa.Column("specification_version", sa.Integer(), nullable=True),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("actor_type", sa.String(), nullable=False),
        sa.Column("actor_identity", sa.String(), nullable=False),
        sa.Column("event_type", sa.String(), nullable=False),
        sa.Column("event_details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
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
        sa.CheckConstraint(
            "(experiment_id IS NULL) = (specification_version IS NULL)", name="audit_scope"
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["app_user.user_id"],
        ),
        sa.ForeignKeyConstraint(
            ["experiment_id", "specification_version"],
            [
                "experiment_specification_version.experiment_id",
                "experiment_specification_version.specification_version",
            ],
        ),
        sa.PrimaryKeyConstraint("event_id"),
    )
    op.create_index(op.f("ix_audit_event_actor_id"), "audit_event", ["actor_id"], unique=False)
    op.create_index(
        "ix_audit_history", "audit_event", ["experiment_id", "occurred_at"], unique=False
    )
    op.create_table(
        "scenario",
        sa.Column(
            "scenario_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("specification_version", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("position >= 0", name="scenario_position"),
        sa.ForeignKeyConstraint(
            ["experiment_id", "specification_version"],
            [
                "experiment_specification_version.experiment_id",
                "experiment_specification_version.specification_version",
            ],
        ),
        sa.PrimaryKeyConstraint("scenario_id"),
        sa.UniqueConstraint("experiment_id", "specification_version", "position"),
    )
    op.create_table(
        "scenario_instance",
        sa.Column(
            "instance_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("instance_number", sa.Integer(), nullable=False),
        sa.Column("parameter_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.CheckConstraint(
            "jsonb_typeof(parameter_values) = 'object' AND parameter_values <> '{}'::jsonb",
            name="instance_parameters",
        ),
        sa.CheckConstraint("instance_number > 0", name="instance_positive"),
        sa.ForeignKeyConstraint(
            ["scenario_id"],
            ["scenario.scenario_id"],
        ),
        sa.PrimaryKeyConstraint("instance_id"),
        sa.UniqueConstraint("scenario_id", "instance_number"),
    )

    op.create_foreign_key(
        "fk_experiment_current",
        "experiment",
        "experiment_specification_version",
        ["experiment_id", "specification_version"],
        ["experiment_id", "specification_version"],
        initially="DEFERRED",
        deferrable=True,
    )
    op.execute("""
    CREATE FUNCTION f9_canonical(doc jsonb) RETURNS text
    LANGUAGE plpgsql IMMUTABLE STRICT AS $$
    BEGIN
        CASE jsonb_typeof(doc)
          WHEN 'object' THEN
            RETURN (SELECT '{' || coalesce(string_agg(
                to_jsonb(k)::text || ':' || f9_canonical(v), ',' ORDER BY k COLLATE "C"
            ), '') || '}' FROM jsonb_each(doc) AS item(k,v));
          WHEN 'array' THEN
            RETURN (SELECT '[' || coalesce(string_agg(f9_canonical(v), ',' ORDER BY i), '')
                    || ']' FROM jsonb_array_elements(doc) WITH ORDINALITY AS item(v,i));
          WHEN 'number' THEN RETURN trim_scale(doc::text::numeric)::text;
          ELSE RETURN doc::text;
        END CASE;
    END $$""")
    op.execute("""
    CREATE FUNCTION f9_hash_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        NEW.specification_definition_hash :=
            encode(sha256(convert_to(f9_canonical(NEW.specification), 'UTF8')), 'hex');
        RETURN NEW;
    END $$""")
    op.execute("""
    CREATE TRIGGER hash_snapshot BEFORE INSERT ON experiment_specification_version
    FOR EACH ROW EXECUTE FUNCTION f9_hash_snapshot()""")
    op.execute("""
    CREATE FUNCTION f9_guard_experiment() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF TG_OP = 'INSERT' THEN
            IF NEW.specification_version <> 1 THEN
                RAISE EXCEPTION 'Expected initial revision 1' USING ERRCODE = '23514';
            END IF;
        ELSIF NEW.specification_version <> OLD.specification_version + 1
           OR NEW.experiment_id <> OLD.experiment_id
           OR NEW.created_by <> OLD.created_by OR NEW.created_at <> OLD.created_at
           OR NEW.source_type <> OLD.source_type
           OR NEW.source_experiment_id IS DISTINCT FROM OLD.source_experiment_id
           OR NOT EXISTS (SELECT FROM experiment_specification_version
                WHERE experiment_id = OLD.experiment_id
                  AND specification_version = NEW.specification_version)
        THEN
            RAISE EXCEPTION 'Append a revision to advance the experiment' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END $$""")
    op.execute("""
    CREATE TRIGGER guard_experiment BEFORE INSERT OR UPDATE ON experiment
    FOR EACH ROW EXECUTE FUNCTION f9_guard_experiment()""")
    op.execute("""
    CREATE FUNCTION f9_publish_revision() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF NEW.specification_version > 1 THEN
            UPDATE experiment SET specification_version = NEW.specification_version,
                updated_at = greatest(updated_at, clock_timestamp())
            WHERE experiment_id = NEW.experiment_id
              AND specification_version = NEW.specification_version - 1
              AND EXISTS (SELECT FROM experiment_specification_version AS previous
                          WHERE previous.experiment_id = NEW.experiment_id
                            AND previous.specification_version = NEW.specification_version - 1
                            AND previous.specification <> NEW.specification);
            IF NOT FOUND THEN
                RAISE EXCEPTION 'Stale, skipped or unchanged revision' USING ERRCODE = '23514';
            END IF;
        END IF;

        INSERT INTO scenario (experiment_id, specification_version, position)
        SELECT NEW.experiment_id, NEW.specification_version, i
        FROM generate_series(0, jsonb_array_length(NEW.specification->'scenarios') - 1) AS s(i);

        INSERT INTO audit_event (experiment_id, specification_version, actor_type,
                                 actor_id, actor_identity, event_type, event_details)
        SELECT NEW.experiment_id, NEW.specification_version, 'user',
               NEW.actor_id, identity_key, 'SPECIFICATION_RECORDED',
               jsonb_build_object('hash', NEW.specification_definition_hash)
        FROM app_user WHERE user_id = NEW.actor_id;
        RETURN NULL;
    END $$""")
    op.execute("""
    CREATE TRIGGER publish_revision AFTER INSERT ON experiment_specification_version
    FOR EACH ROW EXECUTE FUNCTION f9_publish_revision()""")
    op.execute("""
    CREATE FUNCTION f9_check_scenario() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF NOT EXISTS (
            SELECT FROM experiment_specification_version
            WHERE experiment_id = NEW.experiment_id
              AND specification_version = NEW.specification_version
              AND jsonb_typeof(specification->'scenarios'->NEW.position) = 'object'
        ) THEN
            RAISE EXCEPTION 'Unknown scenario position' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END $$""")
    op.execute("""
    CREATE TRIGGER check_scenario BEFORE INSERT ON scenario
    FOR EACH ROW EXECUTE FUNCTION f9_check_scenario()""")
    op.execute("""
    CREATE FUNCTION f9_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        RAISE EXCEPTION 'Append-only history' USING ERRCODE = '23514';
    END $$""")
    for table in ("experiment_specification_version", "scenario", "audit_event"):
        op.execute(f"""
        CREATE TRIGGER immutable_history BEFORE UPDATE OR DELETE OR TRUNCATE ON {table}
        FOR EACH STATEMENT EXECUTE FUNCTION f9_immutable()""")


def downgrade() -> None:
    # Never discard pilot records during a downgrade.
    op.execute("""
    DO $$ BEGIN
        LOCK TABLE app_user, experiment, experiment_specification_version,
            scenario, scenario_instance, audit_event IN ACCESS EXCLUSIVE MODE;
        IF EXISTS (SELECT FROM app_user) OR EXISTS (SELECT FROM audit_event) THEN
            RAISE EXCEPTION 'Downgrade requires empty F9 tables';
        END IF;
    END $$""")
    op.drop_constraint("fk_experiment_current", "experiment", type_="foreignkey")
    op.drop_table("scenario_instance")
    op.drop_table("scenario")
    op.drop_index("ix_audit_history", table_name="audit_event")
    op.drop_index(op.f("ix_audit_event_actor_id"), table_name="audit_event")
    op.drop_table("audit_event")
    op.drop_index(
        op.f("ix_experiment_specification_version_actor_id"),
        table_name="experiment_specification_version",
    )
    op.drop_table("experiment_specification_version")
    op.drop_index(op.f("ix_experiment_source_experiment_id"), table_name="experiment")
    op.drop_index(op.f("ix_experiment_created_by"), table_name="experiment")
    op.drop_table("experiment")
    op.drop_table("app_user")
    for function in (
        "immutable",
        "check_scenario",
        "publish_revision",
        "guard_experiment",
        "hash_snapshot",
    ):
        op.execute(f"DROP FUNCTION f9_{function}()")
    op.execute("DROP FUNCTION f9_canonical(jsonb)")
