from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from math import isfinite
from typing import Any


class Classification(StrEnum):
    SAFE = "SAFE"
    WARNING = "WARNING"
    FAILURE = "FAILURE"
    NOT_EVALUABLE = "NOT_EVALUABLE"


class CandidateStatus(StrEnum):
    PROPOSED = "PROPOSED"
    INVALID = "INVALID"
    DUPLICATE = "DUPLICATE"
    REJECTED = "REJECTED"
    EXECUTED = "EXECUTED"


@dataclass(frozen=True)
class Candidate:
    x1: float
    x2: float

    def key(self) -> tuple[float, float]:
        return (round(self.x1, 12), round(self.x2, 12))


@dataclass(frozen=True)
class ParameterSpace:
    """Two-dimensional synthetic normalized space, with independently validated bounds."""

    x1_bounds: tuple[float, float] = (0.0, 1.0)
    x2_bounds: tuple[float, float] = (0.0, 1.0)
    version: str = "normalized-2d-v1"

    def __post_init__(self) -> None:
        for name, bounds in (("x1", self.x1_bounds), ("x2", self.x2_bounds)):
            if len(bounds) != 2 or not all(isfinite(v) for v in bounds) or bounds[0] >= bounds[1]:
                raise ValueError(f"{name} bounds must be finite and increasing")

    def validate(self, point: Candidate) -> list[str]:
        errors: list[str] = []
        for name, value, bounds in (
            ("x1", point.x1, self.x1_bounds),
            ("x2", point.x2, self.x2_bounds),
        ):
            if not isfinite(value):
                errors.append(f"{name} must be finite")
            elif not bounds[0] <= value <= bounds[1]:
                errors.append(f"{name}={value} is outside [{bounds[0]}, {bounds[1]}]")
        return errors


@dataclass(frozen=True)
class SessionConfig:
    strategy: str
    budget: int
    seed: int
    mode: str = "automated"
    strategy_version: str | None = None
    evaluator_version: str = "synthetic-regions-v1"
    benchmark_version: str = "synthetic-2d-v1"
    noise_probability: float = 0.0
    space: ParameterSpace = field(default_factory=ParameterSpace)
    grid_resolution: tuple[int, int] | None = None
    max_candidate_proposals: int | None = None

    def __post_init__(self) -> None:
        if self.strategy not in {
            "random",
            "grid",
            "sobol",
            "latin_hypercube",
            "gpc_uncertainty",
            "gpc_boundary",
            "rf_uncertainty",
            "rf_boundary",
            "adaptive_boundary_refinement",
        }:
            raise ValueError("unsupported search strategy")
        if self.mode not in {"automated", "interactive"}:
            raise ValueError("mode must be 'automated' or 'interactive'")
        if isinstance(self.budget, bool) or not isinstance(self.budget, int) or self.budget < 1:
            raise ValueError("budget must be a positive integer")
        if not 0.0 <= self.noise_probability <= 1.0:
            raise ValueError("noise_probability must be between 0 and 1")
        if self.grid_resolution is not None:
            if len(self.grid_resolution) != 2 or any(
                isinstance(n, bool) or not isinstance(n, int) or n < 1 for n in self.grid_resolution
            ):
                raise ValueError("grid_resolution must contain two positive integers")
        if self.max_candidate_proposals is not None:
            if (
                isinstance(self.max_candidate_proposals, bool)
                or not isinstance(self.max_candidate_proposals, int)
                or self.max_candidate_proposals < 1
            ):
                raise ValueError("max_candidate_proposals must be a positive integer")

    @property
    def proposal_limit(self) -> int:
        return self.max_candidate_proposals or self.budget * 10


@dataclass
class CandidateRecord:
    sequence: int
    candidate: Candidate
    status: CandidateStatus = CandidateStatus.PROPOSED
    validation_errors: list[str] = field(default_factory=list)
    validated: bool = False
    review_decision: str | None = None
    execution_id: str | None = None
    execution_status: str | None = None
    classification: Classification | None = None
    budget_consumed: bool = False
    selection_score: float | None = None
    selection_rationale: str | None = None
    strategy_metadata: dict[str, Any] = field(default_factory=dict)
    execution_error: str | None = None


@dataclass(frozen=True)
class LocalExecutionApproval:
    session_id: str
    candidate_sequence: int
    candidate_key: tuple[float, float]
    parameter_space_version: str
    decision_id: str
    scope: str = "LOCAL_POC_ONLY"


@dataclass(frozen=True)
class SyntheticExecutionRequest:
    session_id: str
    candidate_sequence: int
    candidate: Candidate
    parameter_space: ParameterSpace
    approval: LocalExecutionApproval


@dataclass(frozen=True)
class Observation:
    candidate_sequence: int
    candidate: Candidate
    classification: Classification
    evaluator_version: str
    provenance: str = "SYNTHETIC"


@dataclass
class SessionResult:
    session_id: str
    config: SessionConfig
    candidates: list[CandidateRecord] = field(default_factory=list)
    observations: list[Observation] = field(default_factory=list)
    transitions: list[dict[str, Any]] = field(default_factory=list)
    review_decisions: list[dict[str, Any]] = field(default_factory=list)
    boundary_estimate: dict[str, Any] | None = None
    termination_reason: str = "RUNNING"
    budget_consumed: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
