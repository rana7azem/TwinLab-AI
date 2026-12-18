
from unittest.mock import patch

import pytest

from app.modules.agents.engineering_agent.graph import (
    create_experiment_draft,
)
from app.modules.agents.engineering_agent.llm_planner import (
    LLMExperimentDraft,
    ParameterRange,
    generate_llm_experiment,
)
from app.modules.agents.engineering_agent.schemas import (
    ExperimentDraft,
    ScenarioDraft,
)

OBJECTIVE = "Test emergency braking under heavy rain"


@pytest.fixture
def llm_response():
    return LLMExperimentDraft(
        scenario=ScenarioDraft(
            name="Heavy rain braking",
            environment="road",
            weather="heavy_rain",
            road_surface="wet",
            traffic_level="low",
        ),
        parameter_ranges=[
            ParameterRange(
                name="speed_kmh",
                values=[30.0, 50.0, 70.0],
            ),
        ],
        evaluation_metrics=[
            "collision",
            "stopping_distance",
        ],
        number_of_runs=3,
    )


def test_llm_generates_valid_experiment(llm_response):
    with patch(
        "app.modules.agents.engineering_agent.llm_planner.ChatGoogleGenerativeAI"
    ) as mock_model:
        planner = mock_model.return_value.with_structured_output.return_value
        planner.invoke.return_value = llm_response

        draft = generate_llm_experiment(OBJECTIVE)

    assert isinstance(draft, ExperimentDraft)
    assert draft.objective == OBJECTIVE
    assert draft.parameter_ranges == {
        "speed_kmh": [30.0, 50.0, 70.0]
    }
    assert draft.number_of_runs == 3
    planner.invoke.assert_called_once()


def test_llm_inside_langgraph(llm_response):
    with patch(
        "app.modules.agents.engineering_agent.llm_planner.ChatGoogleGenerativeAI"
    ) as mock_model:
        planner = mock_model.return_value.with_structured_output.return_value
        planner.invoke.return_value = llm_response

        result = create_experiment_draft(
            OBJECTIVE,
            use_llm=True,
        )

    assert result["use_llm"] is True
    assert result["validation"]["valid"] is True
    assert result["validation"]["errors"] == []
    assert result["scenario"] is not None
    assert result["scenario"]["status"] == "draft"
    planner.invoke.assert_called_once()


def test_baseline_does_not_call_llm():
    with patch(
        "app.modules.agents.engineering_agent.graph.generate_llm_experiment"
    ) as mock_llm:
        result = create_experiment_draft(OBJECTIVE)

    mock_llm.assert_not_called()
    assert result["validation"]["valid"] is True


def test_duplicate_parameters_are_rejected(llm_response):
    llm_response.parameter_ranges.append(
        ParameterRange(
            name="speed_kmh",
            values=[80.0],
        )
    )

    with patch(
        "app.modules.agents.engineering_agent.llm_planner.ChatGoogleGenerativeAI"
    ) as mock_model:
        planner = mock_model.return_value.with_structured_output.return_value
        planner.invoke.return_value = llm_response

        with pytest.raises(ValueError, match="Duplicate parameter"):
            generate_llm_experiment(OBJECTIVE)


def test_llm_failure_is_not_silently_ignored():
    with patch(
        "app.modules.agents.engineering_agent.graph.generate_llm_experiment",
        side_effect=RuntimeError("LLM unavailable"),
    ):
        with pytest.raises(RuntimeError, match="LLM unavailable"):
            create_experiment_draft(
                OBJECTIVE,
                use_llm=True,
            )
