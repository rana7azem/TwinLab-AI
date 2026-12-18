from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4

from app.modules.agents.red_team.domain import (
    Candidate,
    Classification,
    SyntheticExecutionRequest,
)


class SyntheticEvaluator(Protocol):
    version: str
    benchmark_version: str
    noise_probability: float

    def evaluate(self, point: Candidate) -> Classification: ...


@dataclass(frozen=True)
class SyntheticExecutionRecord:
    execution_id: str
    candidate_sequence: int
    candidate: Candidate
    status: str
    result: Classification | None
    provenance: str = "SYNTHETIC"


class SyntheticExecutionAdapter:
    """Replaceable PoC execution port; creates no canonical TwinLab Run records."""

    def __init__(
        self,
        evaluator: SyntheticEvaluator,
        fail_sequences: set[int] | None = None,
        not_evaluable_sequences: set[int] | None = None,
    ):
        self._evaluator = evaluator
        self._fail_sequences = fail_sequences or set()
        self._not_evaluable_sequences = not_evaluable_sequences or set()

    @property
    def evaluator_version(self) -> str:
        return self._evaluator.version

    @property
    def benchmark_version(self) -> str:
        return self._evaluator.benchmark_version

    @property
    def noise_probability(self) -> float:
        return self._evaluator.noise_probability

    def execute(self, request: SyntheticExecutionRequest) -> SyntheticExecutionRecord:
        candidate = request.candidate
        candidate_sequence = request.candidate_sequence
        approval = request.approval
        if request.parameter_space.validate(candidate):
            raise PermissionError("candidate must pass parameter-space validation before execution")
        if (
            not approval.decision_id
            or approval.scope != "LOCAL_POC_ONLY"
            or approval.session_id != request.session_id
            or approval.candidate_sequence != candidate_sequence
            or approval.candidate_key != candidate.key()
            or approval.parameter_space_version != request.parameter_space.version
        ):
            raise PermissionError("candidate must carry matching local PoC approval evidence")
        execution_id = f"synthetic-exec-{uuid4()}"
        if candidate_sequence in self._fail_sequences:
            return SyntheticExecutionRecord(
                execution_id, candidate_sequence, candidate, "FAILED", None
            )
        if candidate_sequence in self._not_evaluable_sequences:
            return SyntheticExecutionRecord(
                execution_id,
                candidate_sequence,
                candidate,
                "COMPLETED",
                Classification.NOT_EVALUABLE,
            )
        return SyntheticExecutionRecord(
            execution_id,
            candidate_sequence,
            candidate,
            "COMPLETED",
            self._evaluator.evaluate(candidate),
        )
