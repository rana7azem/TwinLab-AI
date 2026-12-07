import pytest
from pydantic import ValidationError

from app.modules.agents.engineering_agent.schemas import (
    ExperimentDraft,
    MockScenarioResult,
    ValidationResult,
)
from app.modules.agents.engineering_agent.tools import create_scenario, validate_experiment


def valid_draft_data() -> dict:
    return {
        "objective": "Test vehicle braking",
        "scenario": {
            "name": "Dry-road braking",
            "environment": "road",
            "weather": "clear",
            "road_surface": "dry",
            "traffic_level": "low",
        },
        "parameter_ranges": {"speed_kmh": [30.0, 50.0]},
        "evaluation_metrics": ["stopping_distance"],
        "number_of_runs": 2,
    }


def test_experiment_draft_rejects_unknown_fields():
    data = valid_draft_data()
    data["unexpected"] = "not allowed"

    with pytest.raises(ValidationError):
        ExperimentDraft.model_validate(data)


def test_experiment_draft_rejects_missing_fields():
    data = valid_draft_data()
    del data["evaluation_metrics"]

    with pytest.raises(ValidationError):
        ExperimentDraft.model_validate(data)


@pytest.mark.parametrize(
    "parameter_ranges",
    [
        {},
        {" ": [30.0]},
        {"speed_kmh": []},
        {"speed_kmh": [float("nan")]},
        {"speed_kmh": [float("inf")]},
    ],
)
def test_experiment_draft_rejects_invalid_parameter_ranges(parameter_ranges):
    data = valid_draft_data()
    data["parameter_ranges"] = parameter_ranges

    with pytest.raises(ValidationError):
        ExperimentDraft.model_validate(data)


@pytest.mark.parametrize("metrics", [[], ["   "]])
def test_experiment_draft_requires_non_empty_metrics(metrics):
    data = valid_draft_data()
    data["evaluation_metrics"] = metrics

    with pytest.raises(ValidationError):
        ExperimentDraft.model_validate(data)


@pytest.mark.parametrize("run_count", [0, -1, 10_001, 1.5])
def test_experiment_draft_rejects_invalid_run_counts(run_count):
    data = valid_draft_data()
    data["number_of_runs"] = run_count

    with pytest.raises(ValidationError):
        ExperimentDraft.model_validate(data)


def test_experiment_draft_rejects_blank_scenario_fields():
    data = valid_draft_data()
    data["scenario"]["weather"] = "   "

    with pytest.raises(ValidationError):
        ExperimentDraft.model_validate(data)


@pytest.mark.parametrize(
    ("valid", "errors"),
    [(True, []), (False, ["A validation error."])],
)
def test_validation_result_accepts_consistent_values(valid, errors):
    result = ValidationResult(valid=valid, errors=errors)

    assert result.valid is valid
    assert result.errors == errors


@pytest.mark.parametrize(
    ("valid", "errors"),
    [(True, ["A validation error."]), (False, [])],
)
def test_validation_result_rejects_inconsistent_values(valid, errors):
    with pytest.raises(ValidationError, match="valid must be true"):
        ValidationResult(valid=valid, errors=errors)


def test_validate_experiment_returns_success_for_valid_draft():
    draft = ExperimentDraft.model_validate(valid_draft_data())

    result = validate_experiment(draft)

    assert result == ValidationResult(valid=True)


def test_mock_scenario_uses_explicit_non_persistent_identifier():
    draft = ExperimentDraft.model_validate(valid_draft_data())

    result = create_scenario(draft)

    assert isinstance(result, MockScenarioResult)
    assert result.mock_scenario_id
    assert result.status == "draft"
    assert "in memory only" in result.message
