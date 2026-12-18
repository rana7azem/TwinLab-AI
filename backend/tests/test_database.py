from unittest.mock import MagicMock, patch

import pytest
from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.database import check_database_connection, database_url, verify_test_database


class EnvironmentSettings(Settings):
    model_config = SettingsConfigDict(env_file=None)


@pytest.mark.parametrize("name", ["twinlab", "other", "other_test"])
def test_test_mode_rejects_wrong_url(monkeypatch, name):
    monkeypatch.setenv("TWINLAB_POSTGRES_TESTS", "1")
    monkeypatch.setenv("DATABASE_URL", f"postgresql+psycopg://localhost/{name}")
    with patch("app.core.database.get_settings", return_value=EnvironmentSettings()):
        with pytest.raises(RuntimeError, match="require twinlab_test"):
            database_url()


def test_check_actual_database_even_with_test_url():
    connection = MagicMock()
    connection.dialect.name = "postgresql"
    connection.engine.url.database = "twinlab_test"
    connection.scalar.return_value = "twinlab"
    with pytest.raises(RuntimeError, match="Connected database"):
        verify_test_database(connection)


def test_component_password_round_trip(monkeypatch):
    monkeypatch.setenv("TWINLAB_POSTGRES_TESTS", "1")
    settings = EnvironmentSettings(database_url=None, postgres_password=SecretStr("@:/%?#"))
    with patch("app.core.database.get_settings", return_value=settings):
        url = database_url()
    assert url.database == "twinlab_test"
    assert make_url(url.render_as_string(hide_password=False)) == url


@patch("app.core.database.get_engine")
def test_database_connection_success(mock_get_engine) -> None:
    connection = MagicMock()
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value = connection
    mock_get_engine.return_value = engine

    assert check_database_connection() is True
    connection.execute.assert_called_once()


@patch("app.core.database.get_engine")
def test_database_connection_failure(mock_get_engine) -> None:
    mock_get_engine.side_effect = OperationalError(
        "SELECT 1",
        {},
        RuntimeError("database unavailable"),
    )

    assert check_database_connection() is False
