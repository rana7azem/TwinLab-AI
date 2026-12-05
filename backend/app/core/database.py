from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    global _engine, _session_factory

    if _engine is None:
        database_url = get_settings().database_url
        if not database_url:
            raise RuntimeError("DATABASE_URL is not configured")

        make_url(database_url)
        _engine = create_engine(database_url, pool_pre_ping=True)
        _session_factory = sessionmaker(
            bind=_engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )

    return _engine


def get_session() -> Generator[Session, None, None]:
    get_engine()
    if _session_factory is None:
        raise RuntimeError("Database session factory is not initialized")

    with _session_factory() as session:
        yield session


def check_database_connection() -> bool:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
            return True
    except (RuntimeError, SQLAlchemyError):
        return False
