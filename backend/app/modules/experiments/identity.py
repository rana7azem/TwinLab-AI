"""Explicit local development identity. No authentication or automatic provisioning."""

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.modules.experiments.models import User


def development_engineer(session: Session, settings: Settings) -> User:
    if settings.app_env != "development" or settings.development_engineer_id is None:
        raise RuntimeError("Development identity is disabled")
    engineer = session.get(User, settings.development_engineer_id)
    if engineer is None:
        raise LookupError("Unknown development engineer")
    return engineer
