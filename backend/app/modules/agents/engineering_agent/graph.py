import re
from functools import partial
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.modules.agents.engineering_agent.llm_planner import (
    F9Gemini,
    generate_llm_experiment,
)
from app.modules.agents.engineering_agent.schemas import ExperimentDraft, ScenarioDraft
from app.modules.agents.engineering_agent.tools import create_scenario, validate_experiment


class EngineeringAgentState(TypedDict, total=False):
    """Partial state accepted before the graph validates the request."""

    objective: str
    use_llm: bool
    draft: dict[str, Any]
    validation: dict[str, Any]
    scenario: dict[str, Any] | None


class EngineeringAgentResult(TypedDict):
    objective: str
    use_llm: bool
    draft: dict[str, Any]
    validation: dict[str, Any]
    scenario: dict[str, Any] | None


def understand_request(state: EngineeringAgentState) -> dict[str, Any]:
    objective = state.get("objective")
    if not isinstance(objective, str):
        raise ValueError("Please provide an engineering objective as non-empty text.")
    objective = objective.strip()
    if not objective:
        raise ValueError("Please provide an engineering objective.")
    return {"objective": objective}


def plan_experiment(
    state: EngineeringAgentState, *, gemini: F9Gemini | None = None
) -> dict[str, Any]:
    """Prepare an experiment draft using the selected planner."""
    if "objective" not in state:
        raise KeyError("objective")
    objective = state["objective"]

    if state.get("use_llm", False):
        draft = (
            generate_llm_experiment(objective, gemini=gemini)
            if gemini
            else generate_llm_experiment(objective)
        )
        return {"draft": draft.model_dump(mode="json")}

    is_wet_braking = re.search(r"\bbrak(?:e|es|ed|ing)\b", objective, re.I) and re.search(
        r"\b(?:wet|rain|rainy|raining|rainfall)\b", objective, re.I
    )

    if is_wet_braking:
        scenario = ScenarioDraft(
            name="Emergency braking on a wet road",
            environment="road",
            weather="rain",
            road_surface="wet",
            traffic_level="low",
        )
        parameters = {
            "speed_kmh": [30.0, 50.0, 70.0],
            "friction_coefficient": [0.3, 0.5, 0.7],
        }
        metrics = ["collision", "stopping_distance", "time_to_collision"]
        number_of_runs = 9
    else:
        scenario = ScenarioDraft(
            name="Initial engineering scenario",
            environment="road",
            weather="clear",
            road_surface="dry",
            traffic_level="low",
        )
        parameters = {"speed_kmh": [30.0, 50.0, 70.0]}
        metrics = ["collision", "stopping_distance"]
        number_of_runs = 3

    draft = ExperimentDraft(
        objective=objective,
        scenario=scenario,
        parameter_ranges=parameters,
        evaluation_metrics=metrics,
        number_of_runs=number_of_runs,
    )
    return {"draft": draft.model_dump(mode="json")}


def validate_plan(state: EngineeringAgentState) -> dict[str, Any]:
    if "draft" not in state:
        raise KeyError("draft")
    draft = ExperimentDraft.model_validate(state["draft"])
    result = validate_experiment(draft)
    return {"validation": result.model_dump()}


def prepare_mock_scenario(state: EngineeringAgentState) -> dict[str, Any]:
    if "validation" not in state:
        raise KeyError("validation")
    if not state["validation"]["valid"]:
        return {"scenario": None}
    if "draft" not in state:
        raise KeyError("draft")
    draft = ExperimentDraft.model_validate(state["draft"])
    result = create_scenario(draft)
    return {"scenario": result.model_dump()}


def build_engineering_agent(*, gemini: F9Gemini | None = None):
    workflow = StateGraph(EngineeringAgentState)
    workflow.add_node("understand_request", understand_request)
    # Bind F9 credentials outside the streamed graph state and shared research graph.
    planner = partial(plan_experiment, gemini=gemini) if gemini else plan_experiment
    workflow.add_node("plan_experiment", planner)
    workflow.add_node("validate_plan", validate_plan)
    workflow.add_node("prepare_mock_scenario", prepare_mock_scenario)

    workflow.add_edge(START, "understand_request")
    workflow.add_edge("understand_request", "plan_experiment")
    workflow.add_edge("plan_experiment", "validate_plan")
    workflow.add_edge("validate_plan", "prepare_mock_scenario")
    workflow.add_edge("prepare_mock_scenario", END)

    return workflow.compile()


engineering_agent = build_engineering_agent()


def create_experiment_draft(
    objective: str,
    use_llm: bool = False,
    *,
    gemini: F9Gemini | None = None,
) -> EngineeringAgentResult:
    """Keep the original compiled graph for baseline and research callers."""
    workflow = build_engineering_agent(gemini=gemini) if gemini else engineering_agent
    result = workflow.invoke({"objective": objective, "use_llm": use_llm or gemini is not None})
    return EngineeringAgentResult(
        objective=result["objective"],
        use_llm=result["use_llm"],
        draft=result["draft"],
        validation=result["validation"],
        scenario=result["scenario"],
    )
