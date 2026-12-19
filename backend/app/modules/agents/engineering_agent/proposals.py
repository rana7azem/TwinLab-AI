"""Translate offline plans into reviewable v1 drafts without persistence or execution."""

from collections.abc import Sequence

from langchain_core.exceptions import OutputParserException
from langchain_google_genai.chat_models import GoogleTimeoutError
from pydantic import ValidationError

from app.api.v1.experiments import ExperimentDraft, WireModel
from app.modules.agents.engineering_agent import graph
from app.modules.agents.engineering_agent.llm_planner import F9Gemini
from app.modules.agents.engineering_agent.parameter_mapping import MappingError, map_parameters
from app.modules.agents.engineering_agent.schemas import ExperimentDraft as AgentDraft
from app.modules.agents.engineering_agent.schemas import ValidationResult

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
        try:
            parameters = map_parameters(plan.parameter_ranges)
        except MappingError as exc:
            raise ProposalError(exc.code, [str(exc)]) from exc
        scenario = plan.scenario
        scenarios.append(
            {
                "name": scenario.name,
                "environment": scenario.environment,
                "weather": scenario.weather,
                "roadSurface": scenario.road_surface,
                "trafficLevel": scenario.traffic_level,
                "parameterDefinition": parameters,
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


def generate(objective: str, *, gemini: F9Gemini | None = None) -> Proposal:
    try:
        result = (
            graph.create_experiment_draft(objective, gemini=gemini)
            if gemini
            else graph.create_experiment_draft(objective)
        )
    except MappingError as exc:
        raise ProposalError(exc.code, [str(exc)]) from None
    except (TimeoutError, GoogleTimeoutError):
        raise ProposalError("generation_timeout", ["Proposal generation timed out."]) from None
    except (ValidationError, OutputParserException):
        raise ProposalError("invalid_agent_output", ["Invalid structured proposal."]) from None
    except Exception:
        # The provider boundary must never pass raw exceptions to the browser.
        raise ProposalError("generation_failed", ["Unable to generate a proposal."]) from None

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
        raw = result["draft"]
        try:
            plan = AgentDraft.model_validate(raw, strict=True)
        except ValidationError as exc:
            # The agent checks empty maps and lists in a model-level validator.
            if isinstance(raw, dict) and any(
                not error["loc"] or error["loc"][0] == "parameter_ranges" for error in exc.errors()
            ):
                raise ProposalError(
                    "invalid_parameter_range", ["Provide nonempty lists of finite numeric samples."]
                ) from exc
            raise
        # Pydantic trims keys and parses floats. Never allow this to merge two
        # source names or round a supplied integer before the registry sees it.
        if plan.parameter_ranges != raw["parameter_ranges"]:
            raise ProposalError(
                "invalid_parameter_range", ["Parameter names and samples must round-trip exactly."]
            )
        if result["objective"] != objective or plan.objective != objective:
            raise ProposalError("objective_mismatch", ["The plan changed the requested objective."])
        # result["scenario"] is a mock tool receipt. Only the structured draft is authoritative.
        return Proposal(draft=map_plans([plan]), validation=validation)
    except (ValidationError, KeyError, TypeError) as exc:
        raise ProposalError(
            "invalid_agent_output", ["Invalid agent or v1 draft structure."]
        ) from exc
