from __future__ import annotations

import random
from dataclasses import dataclass

from app.modules.agents.red_team.domain import Candidate, Classification


@dataclass(frozen=True)
class SyntheticOracle:
    """Three bands from z=x1+0.7*x2: SAFE < .70, WARNING [.70,1.15), FAILURE >=1.15.

    Both coordinates are normalized [0,1]. The two reference contours are straight lines
    x1 + 0.7*x2 = 0.70 and = 1.15, clipped to the unit square. Optional label-flip noise
    is seeded and defaults to zero. These arbitrary values have no physical interpretation.
    """

    version: str = "synthetic-regions-v1"
    benchmark_version: str = "synthetic-2d-v1"
    noise_probability: float = 0.0
    seed: int = 0

    def __post_init__(self) -> None:
        if not 0 <= self.noise_probability <= 1:
            raise ValueError("noise_probability must be between 0 and 1")

    def evaluate(self, point: Candidate) -> Classification:
        z = point.x1 + 0.7 * point.x2
        label = (
            Classification.SAFE
            if z < 0.70
            else (Classification.WARNING if z < 1.15 else Classification.FAILURE)
        )
        if (
            self.noise_probability
            and random.Random(
                self.seed + round(point.x1 * 1_000_003) + round(point.x2 * 9_176)
            ).random()
            < self.noise_probability
        ):
            labels = [
                v
                for v in (Classification.SAFE, Classification.WARNING, Classification.FAILURE)
                if v != label
            ]
            return labels[0]
        return label

    @staticmethod
    def reference_boundary(samples_per_contour: int = 101) -> dict[str, list[tuple[float, float]]]:
        """Expose reference geometry solely to reporting/diagnostics, not algorithms/estimator."""
        if samples_per_contour < 2:
            raise ValueError("at least two samples are required")
        output: dict[str, list[tuple[float, float]]] = {}
        for name, threshold in (("SAFE_WARNING", 0.70), ("WARNING_FAILURE", 1.15)):
            points = []
            for i in range(samples_per_contour):
                x2 = i / (samples_per_contour - 1)
                x1 = threshold - 0.7 * x2
                if 0 <= x1 <= 1:
                    points.append((x1, x2))
            output[name] = points
        return output


@dataclass(frozen=True)
class SyntheticNonlinearOracle:
    """Concentric three-class benchmark using squared distance from the unit-square center.

    SAFE when r² < 0.08, WARNING when 0.08 <= r² < 0.16, and FAILURE otherwise.
    It is a versioned synthetic benchmark with no physical interpretation.
    """

    version: str = "synthetic-concentric-regions-v1"
    benchmark_version: str = "synthetic-nonlinear-2d-v1"
    noise_probability: float = 0.0
    seed: int = 0

    def __post_init__(self) -> None:
        if not 0 <= self.noise_probability <= 1:
            raise ValueError("noise_probability must be between 0 and 1")

    def evaluate(self, point: Candidate) -> Classification:
        radius_squared = (point.x1 - 0.5) ** 2 + (point.x2 - 0.5) ** 2
        if radius_squared < 0.08:
            label = Classification.SAFE
        elif radius_squared < 0.16:
            label = Classification.WARNING
        else:
            label = Classification.FAILURE
        if (
            self.noise_probability
            and random.Random(
                self.seed + round(point.x1 * 1_000_003) + round(point.x2 * 9_176)
            ).random()
            < self.noise_probability
        ):
            alternatives = [
                value
                for value in (Classification.SAFE, Classification.WARNING, Classification.FAILURE)
                if value != label
            ]
            return alternatives[0]
        return label
