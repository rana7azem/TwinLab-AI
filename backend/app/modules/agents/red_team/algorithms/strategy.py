from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.modules.agents.red_team.algorithms.sampling import grid_candidates, random_candidates
from app.modules.agents.red_team.domain import Candidate, Observation, ParameterSpace


@dataclass(frozen=True)
class CandidateProposal:
    candidate: Candidate
    score: float | None = None
    rationale: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class SearchStrategy(Protocol):
    name: str
    version: str

    def propose(
        self,
        observations: Sequence[Observation],
        candidate_pool: Sequence[Candidate] = (),
    ) -> CandidateProposal | None: ...


class RandomSearchStrategy:
    name = "random"
    version = "1.0"

    def __init__(self, space: ParameterSpace, seed: int):
        self._points = random_candidates(space, seed)

    def propose(self, observations, candidate_pool=()) -> CandidateProposal:
        del observations, candidate_pool
        return CandidateProposal(next(self._points), rationale="Seeded uniform random proposal")


class GridSearchStrategy:
    name = "grid"
    version = "2.0"

    def __init__(
        self, space: ParameterSpace, budget: int, resolution: tuple[int, int] | None = None
    ):
        self._points = iter(grid_candidates(space, budget, resolution))

    def propose(self, observations, candidate_pool=()) -> CandidateProposal | None:
        del observations, candidate_pool
        try:
            point = next(self._points)
        except StopIteration:
            return None
        return CandidateProposal(
            point, rationale="Next point in deterministic maximin-truncated grid"
        )


class IterableSearchStrategy:
    """Adapter for deterministic candidate iterables used by tests and small experiments."""

    name = "iterable"
    version = "1.0"

    def __init__(self, points):
        self._points: Iterator[Candidate] = iter(points)

    def propose(self, observations, candidate_pool=()) -> CandidateProposal | None:
        del observations, candidate_pool
        try:
            return CandidateProposal(next(self._points), rationale="Injected candidate sequence")
        except StopIteration:
            return None
