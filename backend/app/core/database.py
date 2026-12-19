import os
from collections.abc import Generator

from sqlalchemy import URL, Connection, Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings
from app.core.exceptions import DatabaseUnavailableError

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


class Base(DeclarativeBase):
    """Shared application metadata."""


def database_url() -> URL:
    settings = get_settings()
    testing = os.getenv("TWINLAB_POSTGRES_TESTS") == "1"
    if settings.database_url:
        url = make_url(settings.database_url)
    elif settings.postgres_password and settings.postgres_password.get_secret_value():
        url = URL.create(
            "postgresql+psycopg",
            username=settings.postgres_user,
            password=settings.postgres_password.get_secret_value(),
            host=settings.database_host,
            port=settings.database_port,
            database="twinlab_test" if testing else settings.postgres_db,
        )
    else:
        raise RuntimeError("Set POSTGRES_PASSWORD or DATABASE_URL")
    if testing and (url.get_backend_name() != "postgresql" or url.database != "twinlab_test"):
        raise RuntimeError("PostgreSQL tests require twinlab_test. Check DATABASE_URL.")
    return url


def verify_test_database(connection: Connection) -> None:
    if connection.dialect.name != "postgresql" or connection.engine.url.database != "twinlab_test":
        raise RuntimeError("Refusing a non-test database connection")
    if connection.scalar(text("SELECT current_database()")) != "twinlab_test":
        raise RuntimeError("Connected database is not twinlab_test")


def get_engine() -> Engine:
    global _engine, _session_factory

    url = database_url()
    if _engine is not None and _engine.url != url:
        raise RuntimeError("Database configuration changed. Restart the Python process.")
    if _engine is None:
        connect_args = (
            {"options": "-c timezone=UTC"} if url.get_backend_name() == "postgresql" else {}
        )
        _engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
        _session_factory = sessionmaker(
            bind=_engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )

    return _engine


def get_session() -> Generator[Session, None, None]:
    try:
        get_engine()
    except (RuntimeError, SQLAlchemyError) as exc:
        raise DatabaseUnavailableError from exc
    if _session_factory is None:
        raise DatabaseUnavailableError

    with _session_factory() as session:
        yield session


def check_database_connection() -> bool:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
            return True
    except (RuntimeError, SQLAlchemyError):
        return False
