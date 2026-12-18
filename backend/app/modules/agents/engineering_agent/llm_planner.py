
import os

from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field, FiniteFloat

from app.modules.agents.engineering_agent.schemas import (
    ExperimentDraft,
    ScenarioDraft,
)


class ParameterRange(BaseModel):
    name: str
    values: list[FiniteFloat] = Field(min_length=1)


class LLMExperimentDraft(BaseModel):
    scenario: ScenarioDraft
    parameter_ranges: list[ParameterRange] = Field(min_length=1)
    evaluation_metrics: list[str] = Field(min_length=1)
    number_of_runs: int = Field(ge=1, le=10000)


SYSTEM_PROMPT = """
You are the Engineering Agent of TwinLab AI.

Convert the user's engineering objective into a structured
autonomous vehicle simulation experiment.

Include:
- A scenario with environment, weather, road surface and traffic level.
- Relevant engineering parameters with numerical values.
- Relevant evaluation metrics.
- A reasonable number of simulation runs.

Represent each parameter as a name and a list of numerical values.
Use unique parameter names and include units where appropriate.
Respect the user's specified values and constraints.
Use reasonable assumptions when information is missing.

Do not claim that a simulation has been executed.
Do not invent simulation results.

Generate an experiment proposal for human review.
"""


def generate_llm_experiment(objective: str) -> ExperimentDraft:
    model_name = os.getenv(
        "ENGINEERING_LLM_MODEL",
        "gemini-3.5-flash-lite",
    )

    llm = ChatGoogleGenerativeAI(
        model=model_name,
        timeout=30,
        max_retries=0,
    )

    planner = llm.with_structured_output(
        LLMExperimentDraft,
        method="function_calling",
    )

    result = planner.invoke([
        ("system", SYSTEM_PROMPT),
        ("human", objective),
    ])

    result = LLMExperimentDraft.model_validate(result)

    parameters = {}

    for parameter in result.parameter_ranges:
        if parameter.name in parameters:
            raise ValueError(
                f"Duplicate parameter: {parameter.name}"
            )

        parameters[parameter.name] = parameter.values

    return ExperimentDraft(
        objective=objective,
        scenario=result.scenario,
        parameter_ranges=parameters,
        evaluation_metrics=result.evaluation_metrics,
        number_of_runs=result.number_of_runs,
    )
