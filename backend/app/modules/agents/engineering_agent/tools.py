from typing import NoReturn
from uuid import uuid4

from app.modules.agents.engineering_agent.schemas import (
    ExperimentDraft,
    MockScenarioResult,
    ValidationResult,
)


def validate_experiment(draft: ExperimentDraft) -> ValidationResult:
    """Apply deterministic checks without contacting a simulator."""
    errors: list[str] = []
    if not draft.objective.strip():
        errors.append("The engineering objective is required.")
    if not draft.evaluation_metrics:
        errors.append("At least one evaluation metric is required.")
    if draft.number_of_runs < 1:
        errors.append("The number of runs must be at least one.")
    return ValidationResult(valid=not errors, errors=errors)


def create_scenario(draft: ExperimentDraft) -> MockScenarioResult:
    """Return an in-memory mock identifier, not a persisted TwinLab Scenario."""
    return MockScenarioResult(
        mock_scenario_id=str(uuid4()),
        status="draft",
        message=f"Mock scenario '{draft.scenario.name}' prepared in memory only.",
    )


def run_simulation(*, approved: bool) -> NoReturn:
    """Safety placeholder: simulation execution is unavailable."""
    if not approved:
        raise PermissionError("An engineer must approve an experiment before execution.")
    raise NotImplementedError(
        "Simulation execution is not implemented. No simulator is connected."
    )
