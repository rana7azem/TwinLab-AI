"""Translate offline plans into reviewable v1 drafts without persistence or execution."""

from collections.abc import Sequence

from pydantic import ValidationError

from app.api.v1.experiments import ExperimentDraft, WireModel
from app.modules.agents.engineering_agent import graph
from app.modules.agents.engineering_agent.schemas import ExperimentDraft as AgentDraft
from app.modules.agents.engineering_agent.schemas import ValidationResult

PARAMETERS = {"speed_kmh": "speedKmh", "friction_coefficient": "friction"}
# Only these static messages from tools.validate_experiment are safe to expose.
PUBLIC_ERRORS = {
    "The engineering objective is required.",
    "At least one evaluation metric is required.",
    "The number of runs must be at least one.",
}


class ProposalError(Exception):
    def __init__(self, code: str, errors: list[str]):
        self.code = code
        self.errors = errors


class Proposal(WireModel):
    draft: ExperimentDraft
    validation: ValidationResult


def map_plans(plans: Sequence[AgentDraft]) -> ExperimentDraft:
    """Each internal plan describes one scenario with its own discrete samples."""
    if not plans:
        raise ProposalError("invalid_agent_output", ["No scenario was proposed."])
    first = plans[0]
    scenarios = []
    for plan in plans:
        if (
            plan.objective != first.objective
            or plan.number_of_runs != first.number_of_runs
            or plan.evaluation_metrics != first.evaluation_metrics
        ):
            raise ProposalError("incompatible_plans", ["Scenarios disagree on the shared plan."])
        if plan.parameter_ranges.keys() - PARAMETERS.keys():
            raise ProposalError("unsupported_parameter", ["Unrecognized parameter name or unit."])
        scenario = plan.scenario
        scenarios.append(
            {
                "name": scenario.name,
                "environment": scenario.environment,
                "weather": scenario.weather,
                "roadSurface": scenario.road_surface,
                "trafficLevel": scenario.traffic_level,
                "parameterDefinition": {
                    PARAMETERS[key]: values for key, values in plan.parameter_ranges.items()
                },
            }
        )
    return ExperimentDraft.model_validate(
        {
            "specification": {
                "objective": first.objective,
                "scenarios": scenarios,
                "evaluationMetrics": first.evaluation_metrics,
                "executionPlan": {"runCount": first.number_of_runs},
            }
        }
    )


def generate(objective: str) -> Proposal:
    try:
        result = graph.create_experiment_draft(objective)
    except Exception as exc:
        # The provider boundary must never pass raw exceptions to the browser.
        raise ProposalError("generation_failed", ["Unable to generate a proposal."]) from exc

    try:
        validation = ValidationResult.model_validate(result["validation"], strict=True)
        if not validation.valid:
            raise ProposalError(
                "agent_validation_failed",
                [
                    error if error in PUBLIC_ERRORS else "Agent validation rejected the plan."
                    for error in validation.errors
                ],
            )
        plan = AgentDraft.model_validate(result["draft"], strict=True)
        if result["objective"] != objective or plan.objective != objective:
            raise ProposalError("objective_mismatch", ["The plan changed the requested objective."])
        # result["scenario"] is a mock tool receipt. Only the structured draft is authoritative.
        return Proposal(draft=map_plans([plan]), validation=validation)
    except (ValidationError, KeyError, TypeError) as exc:
        raise ProposalError(
            "invalid_agent_output", ["Invalid agent or v1 draft structure."]
        ) from exc
