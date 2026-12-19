import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_engine, verify_test_database
from app.main import app
from app.modules.experiments.models import User


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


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
def settings(engine, monkeypatch):
    with Session(engine) as db, db.begin():
        actor = User(identity_key=f"api-test:{uuid4()}")
        db.add(actor)
        db.flush()
        config = Settings(app_env="development", development_engineer_id=actor.user_id)
    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: config)
    return config
