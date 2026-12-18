"""Independent synthetic reference geometry and classifications for reporting/holdout only."""

from __future__ import annotations

from math import cos, pi, sin, sqrt
from typing import Protocol

from app.modules.agents.red_team.domain import Candidate, Classification


class SyntheticReference(Protocol):
    benchmark_version: str

    def classify(self, point: Candidate) -> Classification: ...

    def boundary(self, samples_per_contour: int = 101) -> dict[str, list[tuple[float, float]]]: ...


class LinearSyntheticReference:
    benchmark_version = "synthetic-2d-v1"

    def classify(self, point: Candidate) -> Classification:
        value = point.x1 + 0.7 * point.x2
        if value < 0.70:
            return Classification.SAFE
        if value < 1.15:
            return Classification.WARNING
        return Classification.FAILURE

    def boundary(self, samples_per_contour: int = 101) -> dict[str, list[tuple[float, float]]]:
        if samples_per_contour < 2:
            raise ValueError("at least two samples are required")
        result: dict[str, list[tuple[float, float]]] = {}
        for name, threshold in (("SAFE_WARNING", 0.70), ("WARNING_FAILURE", 1.15)):
            points = []
            for i in range(samples_per_contour):
                x2 = i / (samples_per_contour - 1)
                x1 = threshold - 0.7 * x2
                if 0 <= x1 <= 1:
                    points.append((x1, x2))
            result[name] = points
        return result


class NonlinearSyntheticReference:
    benchmark_version = "synthetic-nonlinear-2d-v1"

    def classify(self, point: Candidate) -> Classification:
        radius_squared = (point.x1 - 0.5) ** 2 + (point.x2 - 0.5) ** 2
        if radius_squared < 0.08:
            return Classification.SAFE
        if radius_squared < 0.16:
            return Classification.WARNING
        return Classification.FAILURE

    def boundary(self, samples_per_contour: int = 181) -> dict[str, list[tuple[float, float]]]:
        if samples_per_contour < 3:
            raise ValueError("at least three samples are required")
        result: dict[str, list[tuple[float, float]]] = {}
        for name, radius_squared in (("SAFE_WARNING", 0.08), ("WARNING_FAILURE", 0.16)):
            radius = sqrt(radius_squared)
            result[name] = [
                (
                    0.5 + radius * cos(2 * pi * i / samples_per_contour),
                    0.5 + radius * sin(2 * pi * i / samples_per_contour),
                )
                for i in range(samples_per_contour)
            ]
        return result


def reference_for(benchmark_version: str) -> SyntheticReference:
    if benchmark_version == "synthetic-2d-v1":
        return LinearSyntheticReference()
    if benchmark_version == "synthetic-nonlinear-2d-v1":
        return NonlinearSyntheticReference()
    raise ValueError(f"unknown synthetic benchmark version: {benchmark_version}")
