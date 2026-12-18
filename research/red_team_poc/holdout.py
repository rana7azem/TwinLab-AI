"""Independent reference-grid generation and scoring; never passed to search strategies."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, log

from app.modules.agents.red_team.application.estimation import (
    BoundaryEstimate,
    diagnostic_symmetric_nearest_distance,
    estimate_boundary,
)
from app.modules.agents.red_team.domain import (
    Candidate,
    Classification,
    Observation,
    ParameterSpace,
)
from app.modules.agents.red_team.infrastructure.synthetic.reference import reference_for

CLASS_ORDER = (Classification.SAFE, Classification.WARNING, Classification.FAILURE)
BOUNDARY_TRANSITIONS = ("SAFE_WARNING", "WARNING_FAILURE")


def transition_discovery(estimate: BoundaryEstimate) -> dict:
    point_counts = {
        transition: len(estimate.contours[transition])
        for transition in BOUNDARY_TRANSITIONS
    }
    discovered = {transition: count > 0 for transition, count in point_counts.items()}
    return {
        "transitions": discovered,
        "point_counts": point_counts,
        "both_transitions_discovered": all(discovered.values()),
    }


def boundary_comparison(
    observations: tuple[Observation, ...] | list[Observation],
    native_boundary: dict | None,
    benchmark_version: str,
) -> dict:
    """Score one common observation-only estimate and preserve the workflow's native estimate."""
    common_estimate = estimate_boundary(list(observations))
    native_estimate = (
        BoundaryEstimate.from_dict(native_boundary)
        if native_boundary is not None
        else estimate_boundary(list(observations))
    )
    reference = reference_for(benchmark_version).boundary()
    common_discovery = transition_discovery(common_estimate)
    native_discovery = transition_discovery(native_estimate)
    return {
        "common_boundary_estimate": common_estimate.to_dict(),
        "common_boundary_error": diagnostic_symmetric_nearest_distance(
            common_estimate, reference
        ),
        "common_transition_discovery": common_discovery,
        "native_boundary_estimate": native_estimate.to_dict(),
        "native_boundary_error": diagnostic_symmetric_nearest_distance(
            native_estimate, reference
        ),
        "native_transition_discovery": native_discovery,
    }


@dataclass(frozen=True)
class ReferenceHoldout:
    benchmark_version: str
    resolution: tuple[int, int]
    points: tuple[Candidate, ...]
    labels: tuple[Classification, ...]
    provenance: str = "SYNTHETIC_REFERENCE_HOLDOUT"


def build_reference_holdout(
    benchmark_version: str,
    space: ParameterSpace,
    resolution: tuple[int, int] = (31, 31),
) -> ReferenceHoldout:
    nx, ny = resolution
    if any(isinstance(n, bool) or not isinstance(n, int) or n < 2 for n in resolution):
        raise ValueError("holdout resolution must contain two integers >= 2")
    reference = reference_for(benchmark_version)
    points = tuple(
        Candidate(
            space.x1_bounds[0] + (space.x1_bounds[1] - space.x1_bounds[0]) * i / (nx - 1),
            space.x2_bounds[0] + (space.x2_bounds[1] - space.x2_bounds[0]) * j / (ny - 1),
        )
        for i in range(nx)
        for j in range(ny)
    )
    labels = tuple(reference.classify(point) for point in points)
    return ReferenceHoldout(benchmark_version, resolution, points, labels)


def classification_metrics(
    holdout: ReferenceHoldout,
    probabilities: tuple[tuple[float, ...], ...],
) -> dict:
    if len(holdout.points) != len(probabilities):
        raise ValueError("holdout and prediction counts must match")
    if any(len(row) != len(CLASS_ORDER) for row in probabilities):
        raise ValueError("probabilities must use the fixed SAFE/WARNING/FAILURE class order")
    if any(
        any(not isfinite(value) or value < 0.0 or value > 1.0 for value in row)
        or abs(sum(row) - 1.0) > 1e-6
        for row in probabilities
    ):
        raise ValueError("each probability row must be finite, bounded and sum to one")
    predicted = [CLASS_ORDER[max(range(3), key=lambda i: row[i])] for row in probabilities]
    per_class_recall = {}
    per_class_f1 = {}
    for label in CLASS_ORDER:
        tp = sum(
            actual == label and guess == label
            for actual, guess in zip(holdout.labels, predicted, strict=True)
        )
        fn = sum(
            actual == label and guess != label
            for actual, guess in zip(holdout.labels, predicted, strict=True)
        )
        fp = sum(
            actual != label and guess == label
            for actual, guess in zip(holdout.labels, predicted, strict=True)
        )
        recall = tp / (tp + fn) if tp + fn else 0.0
        precision = tp / (tp + fp) if tp + fp else 0.0
        per_class_recall[label.value] = recall
        per_class_f1[label.value] = (
            2 * precision * recall / (precision + recall) if precision + recall else 0.0
        )
    macro_f1 = sum(per_class_f1.values()) / len(CLASS_ORDER)
    balanced_accuracy = sum(per_class_recall.values()) / len(CLASS_ORDER)
    epsilon = 1e-15
    log_loss = -sum(
        log(max(epsilon, probabilities[i][CLASS_ORDER.index(label)]))
        for i, label in enumerate(holdout.labels)
    ) / len(holdout.labels)
    brier = sum(
        sum(
            (probabilities[i][j] - (1.0 if holdout.labels[i] == label else 0.0)) ** 2
            for j, label in enumerate(CLASS_ORDER)
        )
        for i in range(len(holdout.labels))
    ) / len(holdout.labels)
    return {
        "provenance": "SYNTHETIC_REFERENCE_HOLDOUT",
        "benchmark_version": holdout.benchmark_version,
        "holdout_resolution": list(holdout.resolution),
        "sample_count": len(holdout.labels),
        "macro_f1": macro_f1,
        "balanced_accuracy": balanced_accuracy,
        "per_class_recall": per_class_recall,
        "log_loss": log_loss,
        "multiclass_brier_score": brier,
    }
