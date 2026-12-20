from __future__ import annotations

from collections.abc import Sequence

from app.modules.agents.red_team.algorithms.sampling import latin_hypercube_candidates
from app.modules.agents.red_team.algorithms.strategy import CandidateProposal
from app.modules.agents.red_team.domain import (
    Candidate,
    Classification,
    Observation,
    ParameterSpace,
)


class HybridAdaptiveBoundaryRefinement:
    """Alternate seeded global coverage with midpoint refinement of adjacent-class brackets."""

    name = "adaptive_boundary_refinement"
    version = "hybrid-geometric-v1.0-lhs-global-midpoint"

    ADJACENT_PAIRS = (
        (Classification.SAFE, Classification.WARNING),
        (Classification.WARNING, Classification.FAILURE),
    )

    def __init__(
        self,
        space: ParameterSpace,
        seed: int,
        budget: int,
        *,
        global_fraction: float = 0.5,
        minimum_bracket_length: float = 0.002,
    ) -> None:
        self.space = space
        self.seed = seed
        self.budget = budget
        self.global_attempt_target = max(1, round(budget * global_fraction))
        self.minimum_bracket_length = minimum_bracket_length
        self._lhs = latin_hypercube_candidates(space, budget, seed)
        self._lhs_index = 0
        self._proposal_index = 0

    def propose(
        self,
        observations: Sequence[Observation],
        candidate_pool: Sequence[Candidate] = (),
    ) -> CandidateProposal | None:
        del candidate_pool
        observed = {observation.candidate.key() for observation in observations}
        eligible = [
            observation
            for observation in observations
            if observation.classification
            in (Classification.SAFE, Classification.WARNING, Classification.FAILURE)
        ]

        brackets = self._build_brackets(eligible)
        brackets = [
            bracket for bracket in brackets if bracket["length"] >= self.minimum_bracket_length
        ]

        if self._proposal_index < self.global_attempt_target:
            while self._lhs_index < len(self._lhs):
                candidate = self._lhs[self._lhs_index]
                self._lhs_index += 1
                if candidate.key() not in observed:
                    self._proposal_index += 1
                    return CandidateProposal(
                        candidate,
                        rationale="Global LHS coverage phase",
                        metadata={
                            "phase": "global_exploration",
                            "global_policy": "seeded_latinhypercube",
                            "global_attempt_target": self.global_attempt_target,
                            "bracket_count": len(brackets),
                            "candidate_sequence_policy": "lhs_then_adjacent_midpoints",
                        },
                    )

        if brackets:
            brackets.sort(
                key=lambda bracket: (
                    bracket["length"],
                    bracket["transition_name"],
                    bracket["a"].key(),
                    bracket["b"].key(),
                )
            )
            bracket = brackets[0]
            midpoint = Candidate(
                (bracket["a"].x1 + bracket["b"].x1) / 2.0,
                (bracket["a"].x2 + bracket["b"].x2) / 2.0,
            )
            if midpoint.key() not in observed:
                self._proposal_index += 1
                length = bracket["length"]
                return CandidateProposal(
                    midpoint,
                    score=-length,
                    rationale=f"Midpoint refinement of {bracket['transition_name']} bracket",
                    metadata={
                        "phase": "local_refinement",
                        "global_policy": "seeded_latinhypercube",
                        "bracket_transition": bracket["transition_name"],
                        "bracket_endpoint_a": bracket["a"].key(),
                        "bracket_endpoint_b": bracket["b"].key(),
                        "bracket_length": length,
                        "minimum_bracket_length": self.minimum_bracket_length,
                        "bracket_history_count": len(brackets),
                    },
                )

        while self._lhs_index < len(self._lhs):
            candidate = self._lhs[self._lhs_index]
            self._lhs_index += 1
            if candidate.key() not in observed:
                self._proposal_index += 1
                return CandidateProposal(
                    candidate,
                    rationale="Global exploration fallback; exhausted or invalid brackets",
                    metadata={
                        "phase": "global_fallback",
                        "bracket_count": len(brackets),
                        "global_policy": "seeded_latinhypercube",
                    },
                )
        return None

    def _build_brackets(
        self,
        observations: Sequence[Observation],
    ) -> list[dict[str, object]]:
        brackets: list[dict[str, object]] = []
        for index, first in enumerate(observations):
            for second in observations[index + 1 :]:
                pair = (first.classification, second.classification)
                reverse_pair = (second.classification, first.classification)
                transition = None
                if pair in self.ADJACENT_PAIRS:
                    transition = f"{pair[0].value}/{pair[1].value}"
                elif reverse_pair in self.ADJACENT_PAIRS:
                    transition = f"{reverse_pair[0].value}/{reverse_pair[1].value}"
                if transition is None:
                    continue
                dx = first.candidate.x1 - second.candidate.x1
                dy = first.candidate.x2 - second.candidate.x2
                length = (dx * dx + dy * dy) ** 0.5
                brackets.append(
                    {
                        "a": first.candidate,
                        "b": second.candidate,
                        "length": length,
                        "transition_name": transition,
                    }
                )
        return brackets
