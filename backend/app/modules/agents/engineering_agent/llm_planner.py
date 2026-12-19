import os
from dataclasses import dataclass, field

from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, SecretStr

from app.modules.agents.engineering_agent.parameter_mapping import PARAMETERS, MappingError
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


@dataclass(frozen=True)
class F9Gemini:
    model: str
    key: SecretStr = field(repr=False)


class F9Range(ParameterRange):
    model_config = ConfigDict(strict=True, extra="forbid")
    name: str = Field(pattern=r"^\S(?:.*\S)?$")


class F9Draft(LLMExperimentDraft):
    model_config = ConfigDict(strict=True, extra="forbid")
    parameter_ranges: list[F9Range] = Field(min_length=1)


def generate_llm_experiment(objective: str, *, gemini: F9Gemini | None = None) -> ExperimentDraft:
    prompt = SYSTEM_PROMPT
    schema = LLMExperimentDraft
    options = {}
    if gemini:
        model_name = gemini.model
        options = {"api_key": gemini.key, "vertexai": False}
        schema = F9Draft
        prompt += """
F9: Use exactly the source name on the left for each applicable quantity.
The right side gives its canonical identifier and required unit.
Keep discrete samples, repeats, roles, conditions, metrics and the requested run budget.
Use finite nonnegative samples. Do not infer missing units or approximate a constraint.
If a constraint cannot be represented, use the parameter name unsupported_constraint
so the proposal is rejected for review. Never omit it or substitute a different quantity.
""" + "\n".join(f"{p.aliases[0]} -> {p.canonical} ({p.unit})" for p in PARAMETERS)
    else:
        model_name = os.getenv("ENGINEERING_LLM_MODEL", "gemini-3.5-flash-lite")

    llm = ChatGoogleGenerativeAI(
        model=model_name,
        timeout=30,
        max_retries=0,
        **options,
    )

    planner = llm.with_structured_output(
        schema,
        method="function_calling",
    )

    result = planner.invoke(
        [
            ("system", prompt),
            ("human", objective),
        ]
    )

    result = schema.model_validate(result)
    if gemini and gemini.key.get_secret_value() in result.model_dump_json():
        raise ValueError("Unsafe provider output")

    parameters = {}

    for parameter in result.parameter_ranges:
        if parameter.name in parameters:
            if gemini:
                raise MappingError("duplicate_parameter", "Repeated Gemini parameter name.")
            raise ValueError(f"Duplicate parameter: {parameter.name}")

        parameters[parameter.name] = parameter.values

    return ExperimentDraft(
        objective=objective,
        scenario=result.scenario,
        parameter_ranges=parameters,
        evaluation_metrics=result.evaluation_metrics,
        number_of_runs=result.number_of_runs,
    )
