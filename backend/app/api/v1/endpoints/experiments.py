from collections.abc import Iterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.experiments import (
    ExperimentDraft,
    ExperimentResponse,
    ReplaceExperimentDraft,
    UUIDString,
)
from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.modules.experiments.service import (
    ExperimentNotFound,
    ExperimentService,
    IdentityUnavailable,
    VersionConflict,
)

router = APIRouter(
    prefix="/experiments",
    tags=["Experiment drafts"],
    responses={503: {"description": "Development identity or database unavailable"}},
)


def experiment_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Iterator[ExperimentService]:
    try:
        yield ExperimentService(session, settings)
    except IdentityUnavailable as exc:
        raise HTTPException(503, {"code": "development_identity_unavailable"}) from exc
    except ExperimentNotFound as exc:
        raise HTTPException(404, {"code": "experiment_not_found"}) from exc
    except VersionConflict as exc:
        raise HTTPException(
            409,
            {
                "code": "version_conflict",
                "requestedVersion": exc.requested,
                "currentVersion": exc.current,
            },
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(503, {"code": "experiment_storage_unavailable"}) from exc


Service = Annotated[ExperimentService, Depends(experiment_service)]


@router.post("", status_code=201)
def create_experiment(
    draft: ExperimentDraft, service: Service, request: Request, response: Response
) -> ExperimentResponse:
    created = service.create(draft)
    response.headers["Location"] = f"{request.url.path}/{created.id}"
    return created


@router.get("")
def list_experiments(
    service: Service,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=9223372036854775807)] = 0,
) -> list[ExperimentResponse]:
    return service.list_current(limit, offset)


@router.get("/{id}", responses={404: {"description": "Experiment not found"}})
def get_experiment(id: UUIDString, service: Service) -> ExperimentResponse:
    return service.get(UUID(id))


@router.put(
    "/{id}",
    responses={
        404: {"description": "Experiment not found"},
        409: {"description": "Expected specification version is stale"},
    },
)
def replace_experiment(
    id: UUIDString, draft: ReplaceExperimentDraft, service: Service
) -> ExperimentResponse:
    return service.replace(UUID(id), draft)
