import pytest

from app.modules.agents.engineering_agent import graph
from app.modules.agents.engineering_agent.graph import create_experiment_draft, engineering_agent
from app.modules.agents.engineering_agent.schemas import ExperimentDraft, ScenarioDraft
from app.modules.agents.engineering_agent.tools import run_simulation


def test_wet_braking_objective_creates_valid_draft():
    result = create_experiment_draft(
        "Test emergency braking on a wet road at different speeds and friction values."
    )

    assert result["validation"]["valid"] is True
    assert result["draft"]["scenario"]["weather"] == "rain"
    assert result["draft"]["scenario"]["road_surface"] == "wet"
    assert result["draft"]["parameter_ranges"]["speed_kmh"] == [30.0, 50.0, 70.0]
    assert result["draft"]["parameter_ranges"]["friction_coefficient"] == [0.3, 0.5, 0.7]
    assert result["draft"]["number_of_runs"] == 9
    assert result["scenario"] is not None
    assert result["scenario"]["status"] == "draft"


def test_generic_objective_creates_valid_draft():
    result = create_experiment_draft("Investigate vehicle behavior on a test road.")

    assert result["validation"]["valid"] is True
    assert result["draft"]["objective"] == "Investigate vehicle behavior on a test road."
    assert result["draft"]["scenario"]["weather"] == "clear"
    assert result["draft"]["number_of_runs"] == 3


@pytest.mark.parametrize("objective", ["   ", None])
def test_empty_or_non_string_objective_is_rejected(objective):
    with pytest.raises(ValueError, match="engineering objective"):
        create_experiment_draft(objective)


def test_graph_rejects_missing_objective_state():
    with pytest.raises(ValueError, match="engineering objective"):
        engineering_agent.invoke({})


def test_mock_scenario_failure_is_not_hidden(monkeypatch):
    def fail_creation(_draft):
        raise RuntimeError("mock scenario preparation failed")

    monkeypatch.setattr(graph, "create_scenario", fail_creation)
    with pytest.raises(RuntimeError, match="mock scenario preparation failed"):
        create_experiment_draft("Investigate vehicle behavior.")


def test_invalid_plan_does_not_prepare_mock_scenario(monkeypatch):
    def unexpected_creation(_draft):
        pytest.fail("scenario preparation must not run for an invalid draft")

    monkeypatch.setattr(graph, "create_scenario", unexpected_creation)
    result = graph.prepare_mock_scenario(
        {
            "draft": {},
            "validation": {"valid": False, "errors": ["Draft rejected."]},
        }
    )

    assert result["scenario"] is None


def test_repeated_workflow_calls_do_not_reuse_prior_state():
    wet_result = create_experiment_draft("Test braking on a wet road.")
    generic_result = create_experiment_draft("Investigate vehicle behavior.")

    assert "friction_coefficient" in wet_result["draft"]["parameter_ranges"]
    assert "friction_coefficient" not in generic_result["draft"]["parameter_ranges"]
    assert generic_result["draft"]["objective"] == "Investigate vehicle behavior."


def test_run_budget_is_independent_of_parameter_grid_size():
    draft = ExperimentDraft(
        objective="Test vehicle braking",
        scenario=ScenarioDraft(
            name="Dry-road braking",
            environment="road",
            weather="clear",
            road_surface="dry",
            traffic_level="low",
        ),
        parameter_ranges={
            "speed_kmh": [30.0, 50.0, 70.0],
            "friction_coefficient": [0.3, 0.5, 0.7],
        },
        evaluation_metrics=["stopping_distance"],
        number_of_runs=4,
    )

    assert draft.number_of_runs == 4


def test_simulation_is_disabled_without_approval():
    with pytest.raises(PermissionError, match="must approve"):
        run_simulation(approved=False)


def test_simulation_is_disabled_even_if_approved():
    with pytest.raises(NotImplementedError, match="not implemented"):
        run_simulation(approved=True)
