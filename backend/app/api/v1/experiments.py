"""Wire models for contracts/api/v1/experiment.schema.json. No persistence dependencies."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    FiniteFloat,
    StrictStr,
    field_validator,
    model_serializer,
)
from pydantic.alias_generators import to_camel


def _positive_integer(value: object) -> int:
    # JSON Schema treats integral JSON numbers such as 1.0 as integers.
    if type(value) is float and value.is_integer():
        return int(value)
    if type(value) is not int:
        raise ValueError("Expected an integer")
    return value


PositiveInteger = Annotated[int, Field(ge=1), BeforeValidator(_positive_integer)]
Text = Annotated[StrictStr, Field(pattern=r"\S")]
UUIDString = Annotated[
    StrictStr, Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
]
UtcTimestamp = Annotated[
    StrictStr,
    Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?Z$"),
]
ExperimentStatus = Literal[
    "DRAFT",
    "VALIDATED",
    "QUEUED",
    "RUNNING",
    "EVALUATING",
    "ANALYZING",
    "COMPLETED",
    "FAILED",
    "ARCHIVED",
]
SourceType = Literal["manual", "ai_drafted", "red_team_candidate", "follow_up"]


class WireModel(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, strict=True)


class DraftFields(WireModel):
    """Optional draft fields may be omitted, but explicit JSON null is invalid."""

    @field_validator("*", mode="before")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Omit the field instead of sending null")
        return value

    @model_serializer(mode="wrap")
    def omit_absent_fields(self, handler):
        return {key: value for key, value in handler(self).items() if value is not None}


class ParameterRange(WireModel):
    min: FiniteFloat
    max: FiniteFloat


ParameterValues = ParameterRange | Annotated[list[FiniteFloat], Field(min_length=1)]


class ScenarioDraft(DraftFields):
    name: Text
    parameter_definition: dict[Text, ParameterValues] = Field(min_length=1)
    environment: Text | None = None
    weather: Text | None = None
    road_surface: Text | None = None
    traffic_level: Text | None = None


class ExecutionPlan(DraftFields):
    run_count: PositiveInteger
    variation_method: Literal["random", "grid"] | None = None


class ExperimentSpecification(DraftFields):
    objective: Text
    scenarios: list[ScenarioDraft]
    name: Text | None = None
    description: StrictStr | None = None
    scenario_family: Text | None = None
    evaluation_metrics: list[Text] | None = Field(default=None, min_length=1)
    execution_plan: ExecutionPlan | None = None


class ExperimentDraft(WireModel):
    specification: ExperimentSpecification


class ReplaceExperimentDraft(ExperimentDraft):
    expected_specification_version: PositiveInteger


class ExperimentResponse(WireModel):
    id: UUIDString
    created_by: UUIDString
    source_type: SourceType
    source_experiment_id: UUIDString | None
    status: ExperimentStatus
    failure_category: Text | None
    created_at: UtcTimestamp
    updated_at: UtcTimestamp
    specification_version: PositiveInteger
    schema_version: Literal["schema:experiment@1"]
    specification: ExperimentSpecification

    @field_validator("created_at", "updated_at")
    @classmethod
    def check_calendar(cls, value: str) -> str:
        datetime.fromisoformat(value)
        return value
