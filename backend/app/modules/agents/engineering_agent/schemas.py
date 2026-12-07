from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    StringConstraints,
    model_validator,
)

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ScenarioDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NonEmptyString
    environment: NonEmptyString
    weather: NonEmptyString
    road_surface: NonEmptyString
    traffic_level: NonEmptyString


class ExperimentDraft(BaseModel):
    """Editable plan with a run budget independent of the parameter search space."""

    model_config = ConfigDict(extra="forbid")

    objective: NonEmptyString
    scenario: ScenarioDraft
    parameter_ranges: dict[NonEmptyString, list[FiniteFloat]]
    evaluation_metrics: list[NonEmptyString] = Field(min_length=1)
    number_of_runs: int = Field(ge=1, le=10_000)

    @model_validator(mode="after")
    def validate_parameter_ranges(self) -> "ExperimentDraft":
        if not self.parameter_ranges:
            raise ValueError("At least one parameter range is required.")
        for values in self.parameter_ranges.values():
            if not values:
                raise ValueError("Each parameter range must contain at least one value.")
        return self


class ValidationResult(BaseModel):
    """A valid result has no errors; an invalid result has one or more errors."""

    valid: bool
    errors: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_consistency(self) -> "ValidationResult":
        if self.valid != (not self.errors):
            raise ValueError("valid must be true exactly when errors is empty.")
        return self


class MockScenarioResult(BaseModel):
    mock_scenario_id: str
    status: str
    message: str
