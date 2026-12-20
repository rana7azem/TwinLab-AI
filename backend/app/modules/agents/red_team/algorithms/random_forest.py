from __future__ import annotations

import random
from collections.abc import Sequence

from sklearn.ensemble import RandomForestClassifier

from app.modules.agents.red_team.algorithms.acquisition import (
    CLASS_ORDER,
    AcquisitionStrategy,
)
from app.modules.agents.red_team.algorithms.strategy import CandidateProposal
from app.modules.agents.red_team.domain import Candidate, Observation

RF_STRATEGY_VERSION = "rf-active-v1.0-64trees-depth8-leaf2"


class RandomForestSearchStrategy:
    """Seeded Random Forest active learning using GPC-style warm-up and acquisition."""

    def __init__(
        self,
        seed: int,
        acquisition: AcquisitionStrategy,
        *,
        minimum_training_observations: int = 12,
        minimum_observations_per_class: int = 2,
        n_estimators: int = 64,
        max_depth: int | None = 8,
        min_samples_leaf: int = 2,
    ) -> None:
        self.seed = seed
        self.acquisition = acquisition
        self.minimum_training_observations = minimum_training_observations
        self.minimum_observations_per_class = minimum_observations_per_class
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self._warmup_sequence: tuple[Candidate, ...] = ()
        self.name = "rf_uncertainty" if acquisition.name == "predictive_entropy" else "rf_boundary"
        self.version = RF_STRATEGY_VERSION

    def propose(
        self,
        observations: Sequence[Observation],
        candidate_pool: Sequence[Candidate] = (),
    ) -> CandidateProposal | None:
        if not candidate_pool:
            return None
        observed_keys = {observation.candidate.key() for observation in observations}
        available = [
            candidate for candidate in candidate_pool if candidate.key() not in observed_keys
        ]
        if not available:
            return None

        eligible = [
            observation for observation in observations if observation.classification in CLASS_ORDER
        ]
        counts = {
            label: sum(observation.classification == label for observation in eligible)
            for label in CLASS_ORDER
        }
        observed_classes = set(counts)
        observed_classes = {label for label, count in counts.items() if count > 0}
        reliable = (
            len(eligible) >= self.minimum_training_observations
            and set(CLASS_ORDER).issubset(observed_classes)
            and min(counts.values()) >= self.minimum_observations_per_class
        )
        if not reliable:
            missing = [label.value for label in CLASS_ORDER if label not in observed_classes]
            warmup_reason = (
                "missing_classes"
                if missing
                else "minimum_training_observations"
                if len(eligible) < self.minimum_training_observations
                else "minimum_observations_per_class"
            )
            point = self._warmup_choice(available, observations)
            return CandidateProposal(
                point,
                rationale=(
                    "Coverage warm-up; defer Random Forest predictions "
                    "until reliability gate"
                ),
                metadata={
                    "cold_start": True,
                    "missing_classes": missing,
                    "warmup_reason": warmup_reason,
                    "warmup_policy": "seeded_latinhypercube_prefix",
                    "minimum_training_observations": self.minimum_training_observations,
                    "minimum_observations_per_class": self.minimum_observations_per_class,
                    "class_counts": {label.value: counts[label] for label in CLASS_ORDER},
                    "prediction_status": "UNAVAILABLE_DURING_COLD_START",
                    "prediction_reliability": "UNAVAILABLE",
                    "model_version": RF_STRATEGY_VERSION,
                    "n_estimators": self.n_estimators,
                    "max_depth": self.max_depth,
                    "min_samples_leaf": self.min_samples_leaf,
                    "class_weight": "balanced",
                    "training_observation_sequences": [
                        observation.candidate_sequence for observation in eligible
                    ],
                },
            )

        model = RandomForestClassifier(
            n_estimators=self.n_estimators,
            max_depth=self.max_depth,
            min_samples_leaf=self.min_samples_leaf,
            class_weight="balanced",
            random_state=self.seed,
            n_jobs=1,
        )
        features = [
            [observation.candidate.x1, observation.candidate.x2] for observation in eligible
        ]
        labels = [observation.classification.value for observation in eligible]
        model.fit(features, labels)
        raw_probabilities = model.predict_proba(
            [[candidate.x1, candidate.x2] for candidate in available]
        )
        present = list(model.classes_)
        probability_rows = [
            [
                row[present.index(label.value)] if label.value in present else 0.0
                for label in CLASS_ORDER
            ]
            for row in raw_probabilities
        ]
        scored = [
            (*self.acquisition.score(probabilities), candidate)
            for candidate, probabilities in zip(available, probability_rows, strict=True)
        ]
        score, rationale, point = max(
            scored,
            key=lambda item: (item[0], -item[2].x1, -item[2].x2),
        )
        return CandidateProposal(
            point,
            score=score,
            rationale=rationale,
            metadata={
                "cold_start": False,
                "model_version": RF_STRATEGY_VERSION,
                "acquisition": self.acquisition.name,
                "prediction_status": "AVAILABLE_EXPLORATORY",
                "prediction_reliability": "UNCALIBRATED_TREE_ENSEMBLE",
                "class_counts": {label.value: counts[label] for label in CLASS_ORDER},
                "observed_classes": [label.value for label in CLASS_ORDER if counts[label] > 0],
                "training_observation_sequences": [
                    observation.candidate_sequence for observation in eligible
                ],
                "n_estimators": self.n_estimators,
                "max_depth": self.max_depth,
                "min_samples_leaf": self.min_samples_leaf,
                "class_weight": "balanced",
                "random_state": self.seed,
                "n_jobs": 1,
            },
        )

    def _warmup_choice(
        self,
        available: Sequence[Candidate],
        observations: Sequence[Observation],
    ) -> Candidate:
        if not self._warmup_sequence:
            count = min(self.minimum_training_observations, len(available))
            rng = random.Random(self.seed)
            x_strata = list(range(count))
            y_strata = list(range(count))
            rng.shuffle(x_strata)
            rng.shuffle(y_strata)
            remaining = list(available)
            selected: list[Candidate] = []
            for index in range(count):
                target_x = (x_strata[index] + rng.random()) / count
                target_y = (y_strata[index] + rng.random()) / count
                point = min(
                    remaining,
                    key=lambda candidate: (
                        (candidate.x1 - target_x) ** 2 + (candidate.x2 - target_y) ** 2,
                        candidate.x1,
                        candidate.x2,
                    ),
                )
                selected.append(point)
                remaining.remove(point)
            self._warmup_sequence = tuple(selected)
        observed = {observation.candidate.key() for observation in observations}
        available_keys = {candidate.key() for candidate in available}
        for candidate in self._warmup_sequence:
            if candidate.key() not in observed and candidate.key() in available_keys:
                return candidate
        return min(
            available,
            key=lambda candidate: (
                candidate.x1,
                candidate.x2,
            ),
        )
