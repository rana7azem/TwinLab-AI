import logging
import os
from dataclasses import dataclass, field

from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, SecretStr

from app.modules.agents.engineering_agent.parameter_mapping import (
    BY_ALIAS,
    PARAMETERS,
    MappingError,
)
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
    diagnostics: bool = False


_CANONICAL = {p.canonical: p for p in PARAMETERS}
_UNSUPPORTED = "unsupported_constraint"
_F9_NAMES = [p.aliases[0] for p in PARAMETERS] + [_UNSUPPORTED]
_LOG = logging.getLogger(__name__)
_DIAGNOSTIC_NAMES = {
    _UNSUPPORTED,
    "weather",
    "road_surface",
    "traffic_level",
    "environment",
    "number_of_runs",
    "evaluation_metrics",
    "speed",
    "sensor_noise_level",
}
_DIAGNOSTIC_NAMES.update(
    f"{name} ({p.unit})" for p in PARAMETERS for name in (p.aliases[0], p.canonical)
)


def _f9_name(raw: str, index: int, seen: dict[str, list[float]], diagnostics: bool) -> str:
    """Fold only exact identities before duplicate detection. Keep unknowns for rejection."""
    entry = _CANONICAL.get(raw) or BY_ALIAS.get(raw)
    name = entry.aliases[0] if entry else raw
    if diagnostics and (not entry or name in seen):
        # Never interpolate arbitrary model output into logs.
        safe = raw if raw in _DIAGNOSTIC_NAMES else "<redacted>"
        _LOG.warning(
            "F9 parameter index=%d name=%s reason=%s",
            index,
            entry.canonical if entry else safe,
            "duplicate_parameter" if name in seen else "unsupported_parameter",
        )
    return name


class F9Range(ParameterRange):
    model_config = ConfigDict(strict=True, extra="forbid")
    # Constrain the provider tool declaration. The registry independently checks
    # returned names, including existing aliases and exact canonical spellings.
    name: str = Field(pattern=r"^\S(?:.*\S)?$", json_schema_extra={"enum": _F9_NAMES})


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
F9: For parameter_ranges use only the exact names below. Units in parentheses
describe the numeric values and must never be appended to a name.
Put environment, weather, road_surface and traffic_level in scenario.
Put metrics in evaluation_metrics and the run count in number_of_runs.
These separate fields are supported and must not appear in parameter_ranges.
Keep discrete samples, repeats, roles, conditions, metrics and the requested run budget.
Use finite nonnegative samples. Do not infer missing units or approximate a constraint.
If a constraint cannot be represented, use the parameter name unsupported_constraint
so the proposal is rejected for review. Never omit it or substitute a different quantity.
""" + "\n".join(f"{p.aliases[0]} ({p.unit})" for p in PARAMETERS)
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

    for index, parameter in enumerate(result.parameter_ranges):
        name = (
            _f9_name(parameter.name, index, parameters, gemini.diagnostics)
            if gemini
            else parameter.name
        )
        if name in parameters:
            if gemini:
                raise MappingError("duplicate_parameter", "Repeated Gemini parameter name.")
            raise ValueError(f"Duplicate parameter: {parameter.name}")

        parameters[name] = parameter.values

    return ExperimentDraft(
        objective=objective,
        scenario=result.scenario,
        parameter_ranges=parameters,
        evaluation_metrics=result.evaluation_metrics,
        number_of_runs=result.number_of_runs,
    )
