from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.modules.agents.red_team.algorithms.sampling import (
    grid_candidates,
    latin_hypercube_candidates,
    random_candidates,
    sobol_candidates,
)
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


class SobolSearchStrategy:
    name = "sobol"
    version = "sobol-scrambled-prefix-v1"

    def __init__(self, space: ParameterSpace, budget: int, seed: int):
        self.seed = seed
        self.requested_budget = budget
        self.points, self.generated_sequence_size = sobol_candidates(space, budget, seed)
        self._index = 0

    def propose(self, observations, candidate_pool=()) -> CandidateProposal | None:
        del observations, candidate_pool
        if self._index >= self.requested_budget:
            return None
        sequence_index = self._index + 1
        point = self.points[self._index]
        self._index += 1
        return CandidateProposal(
            point,
            rationale="Next point in the seeded scrambled Sobol sequence",
            metadata={
                "sampling_method": "scipy.stats.qmc.Sobol",
                "seed": self.seed,
                "scramble": True,
                "requested_budget": self.requested_budget,
                "generated_sequence_size": self.generated_sequence_size,
                "candidate_sequence_index": sequence_index,
                "selection_policy": "consume requested prefix; no labels used",
                "power_of_two_balance_guarantee": self.requested_budget
                == self.generated_sequence_size,
            },
        )


class LatinHypercubeSearchStrategy:
    name = "latin_hypercube"
    version = "latin-hypercube-scrambled-qmc-v1"

    def __init__(self, space: ParameterSpace, budget: int, seed: int):
        self.seed = seed
        self.requested_budget = budget
        self._points = latin_hypercube_candidates(space, budget, seed)
        self._index = 0

    def propose(self, observations, candidate_pool=()) -> CandidateProposal | None:
        del observations, candidate_pool
        if self._index >= self.requested_budget:
            return None
        sequence_index = self._index + 1
        point = self._points[self._index]
        self._index += 1
        return CandidateProposal(
            point,
            rationale="Next point in the fixed seeded Latin Hypercube design",
            metadata={
                "sampling_method": "scipy.stats.qmc.LatinHypercube",
                "seed": self.seed,
                "scramble": True,
                "requested_design_size": self.requested_budget,
                "candidate_sequence_index": sequence_index,
                "selection_policy": "fixed complete design; no labels used",
                "optimization": None,
            },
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
