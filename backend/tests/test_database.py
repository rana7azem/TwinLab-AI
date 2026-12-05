from unittest.mock import MagicMock, patch

from sqlalchemy.exc import OperationalError

from app.core.database import check_database_connection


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
