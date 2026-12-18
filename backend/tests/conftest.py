import os
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient

from app.core.database import get_engine, verify_test_database
from app.main import app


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
