from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import StrictBool

from app.api.v1.endpoints.experiments import Service
from app.api.v1.experiments import ExperimentDraft, ExperimentResponse, Text, UUIDString, WireModel
from app.modules.agents.engineering_agent.llm_planner import F9Gemini
from app.modules.agents.engineering_agent.proposals import Proposal, ProposalError, generate
from app.modules.experiments.service import ProposalChanged

router = APIRouter(prefix="/engineering-agent", tags=["Engineering Agent"])


class Objective(WireModel):
    objective: Text
    planner: Literal["deterministic", "gemini"] = "deterministic"


class Preview(Proposal):
    proposal_id: UUIDString
    planner: Literal["deterministic", "gemini"]
    model: str | None


class Acceptance(WireModel):
    proposal_id: UUIDString
    accepted: StrictBool
    draft: ExperimentDraft


def _preview(objective: str, gemini: F9Gemini | None) -> Proposal:
    try:
        return generate(objective.strip(), gemini=gemini)
    except ProposalError as exc:
        status = {"generation_failed": 502, "generation_timeout": 504}.get(exc.code, 422)
        raise HTTPException(status, {"code": exc.code, "errors": exc.errors}) from exc


@router.post("/draft")
def preview(payload: Objective, service: Service) -> Preview:
    """Generate for review only. No Experiment or mock scenario is persisted."""
    service.require_engineer()
    gemini = None
    if payload.planner == "gemini":
        settings = service.settings
        if not settings.f9_gemini_enabled:
            raise HTTPException(503, {"code": "gemini_disabled"})
        credential = settings.google_api_key
        if not credential or not credential.get_secret_value().strip():
            raise HTTPException(503, {"code": "gemini_credentials_missing"})
        gemini = F9Gemini(settings.f9_gemini_model, credential)
    proposal = _preview(payload.objective, gemini)
    model = gemini.model if gemini else None
    key = service.register_proposal(proposal.draft, model_name=model)
    return Preview.model_validate(
        {
            "proposalId": str(key),
            "planner": "gemini" if gemini else "deterministic",
            "model": model,
            **proposal.model_dump(by_alias=True),
        }
    )


@router.post("/draft/accept", status_code=201)
def accept(
    payload: Acceptance, service: Service, request: Request, response: Response
) -> ExperimentResponse:
    """Accept the server's reviewed snapshot without calling the planner again."""
    if not payload.accepted:
        raise HTTPException(422, {"code": "acceptance_required"})
    try:
        created, first = service.accept_proposal(UUID(payload.proposal_id), payload.draft)
    except ProposalChanged as exc:
        raise HTTPException(409, {"code": "proposal_changed"}) from exc
    if not first:
        response.status_code = 200
    response.headers["Location"] = str(request.url_for("get_experiment", id=created.id).path)
    return created
