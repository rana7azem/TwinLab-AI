from __future__ import annotations

import random
from collections.abc import Sequence

from app.modules.agents.red_team.algorithms.acquisition import (
    CLASS_ORDER,
    AcquisitionStrategy,
)
from app.modules.agents.red_team.algorithms.gpc_model import (
    GaussianProcessClassifierModel,
)
from app.modules.agents.red_team.algorithms.strategy import CandidateProposal
from app.modules.agents.red_team.application.estimation import (
    estimate_boundary,
    estimate_probability_boundary,
)
from app.modules.agents.red_team.domain import Candidate, Observation, ParameterSpace

GPC_STRATEGY_VERSION = (
    "gpc-active-v4.1-stratified_latin_hypercube-low-sample-gate"
)


class GaussianProcessSearchStrategy:
    """Refit GPC from observed labels and acquire one candidate from a fixed pool per call."""

    def __init__(
        self,
        space: ParameterSpace,
        seed: int,
        acquisition: AcquisitionStrategy,
        *,
        minimum_training_observations: int = 12,
        minimum_observations_per_class: int = 2,
        warmup_policy: str = "stratified_latin_hypercube",
    ):
        if minimum_training_observations < 1 or minimum_observations_per_class < 1:
            raise ValueError("minimum training counts must be positive")
        if warmup_policy not in {"stratified_latin_hypercube", "maximin"}:
            raise ValueError("warmup_policy must be 'stratified_latin_hypercube' or 'maximin'")
        self.space = space
        self.seed = seed
        self.acquisition = acquisition
        self.minimum_training_observations = minimum_training_observations
        self.minimum_observations_per_class = minimum_observations_per_class
        self.warmup_policy = warmup_policy
        self.version = (
            GPC_STRATEGY_VERSION
            if warmup_policy == "stratified_latin_hypercube"
            and minimum_training_observations == 12
            and minimum_observations_per_class == 2
            else f"gpc-active-custom-{warmup_policy}-low-sample-gate"
        )
        self._warmup_pool_signature: tuple[tuple[float, float], ...] = ()
        self._warmup_sequence: tuple[Candidate, ...] = ()
        self.name = (
            f"gpc_{'uncertainty' if acquisition.name == 'predictive_entropy' else 'boundary'}"
        )
        self.model = GaussianProcessClassifierModel(
            space,
            random_state=seed,
            minimum_training_observations=minimum_training_observations,
            minimum_observations_per_class=minimum_observations_per_class,
        )

    def propose(
        self,
        observations: Sequence[Observation],
        candidate_pool: Sequence[Candidate] = (),
    ) -> CandidateProposal | None:
        if not candidate_pool:
            return None
        observed = {observation.candidate.key() for observation in observations}
        available = [point for point in candidate_pool if point.key() not in observed]
        if not available:
            return None
        eligible_observations = [
            observation
            for observation in observations
            if observation.classification in CLASS_ORDER
        ]
        observed_classes = {o.classification for o in eligible_observations}
        class_counts = {
            label: sum(o.classification == label for o in eligible_observations)
            for label in CLASS_ORDER
        }
        low_sample = (
            len(eligible_observations) < self.minimum_training_observations
            or min(class_counts.values(), default=0) < self.minimum_observations_per_class
        )
        if not set(CLASS_ORDER).issubset(observed_classes) or low_sample:
            full_pool = tuple(candidate_pool) + tuple(
                observation.candidate for observation in observations
            )
            point = self._warmup_choice(available, observations, full_pool)
            missing = [label.value for label in CLASS_ORDER if label not in observed_classes]
            warmup_reason = (
                "missing_classes"
                if missing
                else "minimum_training_observations"
                if len(eligible_observations) < self.minimum_training_observations
                else "minimum_observations_per_class"
            )
            return CandidateProposal(
                point,
                rationale="Coverage warm-up; collect real labels until minimum training data",
                metadata={
                    "cold_start": True,
                    "missing_classes": missing,
                    "warmup_reason": warmup_reason,
                    "warmup_policy": self.warmup_policy,
                    "minimum_training_observations": self.minimum_training_observations,
                    "minimum_observations_per_class": self.minimum_observations_per_class,
                    "warmup_class_counts": {
                        label.value: count for label, count in class_counts.items()
                    },
                    "prediction_status": (
                        "UNAVAILABLE_DURING_COLD_START" if missing else "DEFERRED_LOW_SAMPLE"
                    ),
                    "prediction_reliability": "UNAVAILABLE" if missing else "LOW_SAMPLE",
                    "unavailable_reason": (
                        "Predictions require all classes plus at least "
                        f"{self.minimum_training_observations} observations and "
                        f"{self.minimum_observations_per_class} observations per class"
                    ),
                    "model_version": self.model.version,
                    "training_observation_sequences": [
                        o.candidate_sequence for o in eligible_observations
                    ],
                },
            )

        self.model.fit(observations)
        probabilities = self.model.predict_proba(available)
        scored = []
        for point, row in zip(available, probabilities, strict=True):
            score, rationale = self.acquisition.score(row)
            scored.append((score, point, rationale))
        score, point, rationale = max(
            scored,
            key=lambda item: (item[0], -item[1].x1, -item[1].x2),
        )
        return CandidateProposal(
            point,
            score=score,
            rationale=rationale,
            metadata={
                "cold_start": False,
                "model_version": self.model.version,
                "kernel": self.model.kernel_description,
                "acquisition": self.acquisition.name,
                "prediction_status": "AVAILABLE_EXPLORATORY",
                "prediction_reliability": self.model.prediction_reliability,
                "class_counts": {
                    label.value: count for label, count in self.model.class_counts.items()
                },
                "training_observation_sequences": list(self.model.training_sequences),
                "observed_classes": [label.value for label in self.model.observed_classes],
            },
        )

    def _warmup_choice(
        self,
        available: Sequence[Candidate],
        observations: Sequence[Observation],
        candidate_pool: Sequence[Candidate],
    ) -> Candidate:
        if self.warmup_policy == "stratified_latin_hypercube":
            if not self._warmup_pool_signature:
                signature = tuple(sorted(point.key() for point in candidate_pool))
                self._warmup_pool_signature = signature
                self._warmup_sequence = self._stratified_sequence(
                    candidate_pool,
                    min(self.minimum_training_observations, len(candidate_pool)),
                )
            observed = {observation.candidate.key() for observation in observations}
            available_keys = {point.key() for point in available}
            for point in self._warmup_sequence:
                if point.key() not in observed and point.key() in available_keys:
                    return point
        return self._space_filling_choice(available, observations)

    def _stratified_sequence(
        self, points: Sequence[Candidate], count: int
    ) -> tuple[Candidate, ...]:
        rng = random.Random(self.seed)
        x_strata = list(range(count))
        y_strata = list(range(count))
        rng.shuffle(x_strata)
        rng.shuffle(y_strata)
        remaining = list(points)
        selected = []
        for index in range(count):
            target_x = (x_strata[index] + rng.random()) / count
            target_y = (y_strata[index] + rng.random()) / count
            point = min(
                remaining,
                key=lambda candidate: (
                    (self._normalize_x(candidate.x1) - target_x) ** 2
                    + (self._normalize_y(candidate.x2) - target_y) ** 2,
                    candidate.x1,
                    candidate.x2,
                ),
            )
            selected.append(point)
            remaining.remove(point)
        return tuple(selected)

    def _normalize_x(self, value: float) -> float:
        return (value - self.space.x1_bounds[0]) / (
            self.space.x1_bounds[1] - self.space.x1_bounds[0]
        )

    def _normalize_y(self, value: float) -> float:
        return (value - self.space.x2_bounds[0]) / (
            self.space.x2_bounds[1] - self.space.x2_bounds[0]
        )

    def _space_filling_choice(
        self, points: Sequence[Candidate], observations: Sequence[Observation]
    ) -> Candidate:
        if not observations:
            center = Candidate(
                (self.space.x1_bounds[0] + self.space.x1_bounds[1]) / 2,
                (self.space.x2_bounds[0] + self.space.x2_bounds[1]) / 2,
            )
            return min(points, key=lambda p: self._normalized_distance(p, center))
        evaluated = [o.candidate for o in observations]
        return max(
            points,
            key=lambda p: (
                min(self._normalized_distance(p, q) for q in evaluated),
                -p.x1,
                -p.x2,
            ),
        )

    def _normalized_distance(self, a: Candidate, b: Candidate) -> float:
        ax = (a.x1 - self.space.x1_bounds[0]) / (self.space.x1_bounds[1] - self.space.x1_bounds[0])
        ay = (a.x2 - self.space.x2_bounds[0]) / (self.space.x2_bounds[1] - self.space.x2_bounds[0])
        bx = (b.x1 - self.space.x1_bounds[0]) / (self.space.x1_bounds[1] - self.space.x1_bounds[0])
        by = (b.x2 - self.space.x2_bounds[0]) / (self.space.x2_bounds[1] - self.space.x2_bounds[0])
        return (ax - bx) ** 2 + (ay - by) ** 2

    def estimate_boundary(
        self, observations: Sequence[Observation], candidate_pool: Sequence[Candidate]
    ):
        """Use observed labels to fit; classify the pool probabilistically for reporting only."""
        if len({o.classification for o in observations}) < 3 or not candidate_pool:
            return estimate_boundary(observations)
        self.model.fit(observations)
        probabilities = self.model.predict_proba(candidate_pool)
        return estimate_probability_boundary(
            candidate_pool,
            probabilities,
            self.model.training_sequences,
        )
