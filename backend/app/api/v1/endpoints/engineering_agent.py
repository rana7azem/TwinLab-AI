from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import StrictBool

from app.api.v1.endpoints.experiments import Service
from app.api.v1.experiments import ExperimentDraft, ExperimentResponse, Text, UUIDString, WireModel
from app.modules.agents.engineering_agent.proposals import Proposal, ProposalError, generate
from app.modules.experiments.service import ProposalChanged

router = APIRouter(prefix="/engineering-agent", tags=["Engineering Agent"])


class Objective(WireModel):
    objective: Text


class Preview(Proposal):
    proposal_id: UUIDString


class Acceptance(WireModel):
    proposal_id: UUIDString
    accepted: StrictBool
    draft: ExperimentDraft


def _preview(objective: str) -> Proposal:
    try:
        return generate(objective.strip())
    except ProposalError as exc:
        status = 502 if exc.code == "generation_failed" else 422
        raise HTTPException(status, {"code": exc.code, "errors": exc.errors}) from exc


@router.post("/draft")
def preview(payload: Objective, service: Service) -> Preview:
    """Generate for review only. No Experiment or mock scenario is persisted."""
    service.require_engineer()
    proposal = _preview(payload.objective)
    key = service.register_proposal(proposal.draft)
    return Preview.model_validate({"proposalId": str(key), **proposal.model_dump(by_alias=True)})


@router.post("/draft/accept", status_code=201)
def accept(
    payload: Acceptance, service: Service, request: Request, response: Response
) -> ExperimentResponse:
    """Reproduce the reviewed deterministic plan before assigning server-side provenance."""
    if not payload.accepted:
        raise HTTPException(422, {"code": "acceptance_required"})
    try:
        created, first = service.accept_proposal(
            UUID(payload.proposal_id), payload.draft, lambda objective: _preview(objective).draft
        )
    except ProposalChanged as exc:
        raise HTTPException(409, {"code": "proposal_changed"}) from exc
    if not first:
        response.status_code = 200
    response.headers["Location"] = str(request.url_for("get_experiment", id=created.id).path)
    return created
