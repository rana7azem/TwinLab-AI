from dataclasses import asdict
from uuid import NAMESPACE_URL, uuid5

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.modules.simulation.longitudinal import SCENARIOS, ScenarioName, run_simulation

router = APIRouter(prefix="/simulation", tags=["simulation"])


class DemoRunRequest(BaseModel):
    scenario: ScenarioName = Field(description=f"One of: {', '.join(SCENARIOS)}")


class TelemetryResponse(BaseModel):
    time: float
    ego_speed: float
    lead_speed: float
    distance_to_lead: float
    ttc: float | None
    throttle: float
    brake: float


class DemoRunResponse(BaseModel):
    run_id: str
    scenario: str
    status: str
    duration: float
    collision: bool
    minimum_ttc: float | None
    initial_ego_speed: float
    final_ego_speed: float
    maximum_braking: float
    steps: int
    telemetry: list[TelemetryResponse]
    final_agent_decision: dict


@router.post("/demo-run", response_model=DemoRunResponse)
async def demo_run(request: DemoRunRequest) -> DemoRunResponse:
    result = run_simulation(request.scenario)
    final_decision = result.decisions[-1].model_dump() if result.decisions else {}
    return DemoRunResponse(
        run_id=str(uuid5(NAMESPACE_URL, f"twinlab-demo:{result.scenario}")),
        scenario=result.scenario,
        status="succeeded",
        duration=result.duration,
        collision=result.collision,
        minimum_ttc=result.minimum_ttc,
        initial_ego_speed=result.initial_ego_speed,
        final_ego_speed=result.final_ego_speed,
        maximum_braking=result.maximum_braking,
        steps=result.steps,
        telemetry=[TelemetryResponse.model_validate(asdict(sample)) for sample in result.telemetry],
        final_agent_decision=final_decision,
    )
