from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from math import hypot

from app.modules.agents.red_team.domain import Candidate, Classification, Observation


@dataclass(frozen=True)
class BoundaryPoint:
    x1: float
    x2: float
    transition: str
    score: float | None = None


@dataclass(frozen=True)
class BoundaryEstimate:
    representation_version: str
    estimator_version: str
    input_candidate_sequences: tuple[int, ...]
    points: tuple[BoundaryPoint, ...]

    @classmethod
    def from_dict(cls, value: dict) -> BoundaryEstimate:
        """Rebuild the shared point-cloud value stored in a session result."""
        if value.get("representation_version") != "boundary-point-cloud-v1":
            raise ValueError("unsupported boundary representation")
        return cls(
            representation_version=value["representation_version"],
            estimator_version=value["estimator_version"],
            input_candidate_sequences=tuple(value.get("input_candidate_sequences", ())),
            points=tuple(
                BoundaryPoint(
                    float(point["x1"]),
                    float(point["x2"]),
                    str(point["transition"]),
                    None if point.get("score") is None else float(point["score"]),
                )
                for point in value.get("points", ())
            ),
        )

    @property
    def contours(self) -> dict[str, tuple[tuple[float, float], ...]]:
        names = ("SAFE_WARNING", "WARNING_FAILURE")
        return {
            name: tuple((point.x1, point.x2) for point in self.points if point.transition == name)
            for name in names
        }

    def to_dict(self) -> dict:
        return {
            "provenance": "SYNTHETIC",
            "representation_version": self.representation_version,
            "estimator_version": self.estimator_version,
            "input_candidate_sequences": list(self.input_candidate_sequences),
            "points": [
                {
                    "x1": point.x1,
                    "x2": point.x2,
                    "transition": point.transition,
                    "score": point.score,
                }
                for point in self.points
            ],
            "contours": {k: [list(p) for p in v] for k, v in self.contours.items()},
        }


def estimate_boundary(observations: list[Observation]) -> BoundaryEstimate:
    """Estimate a boundary point cloud from local neighboring observations only.

    For each observation, inspect its three nearest labeled neighbors. A midpoint is
    retained only when the pair has adjacent classes. This does not access the oracle or
    reference geometry and remains a descriptive, resolution-dependent estimate.
    """
    rank = {Classification.SAFE: 0, Classification.WARNING: 1, Classification.FAILURE: 2}
    evaluable = [o for o in observations if o.classification in rank]
    pairs: set[tuple[int, int]] = set()
    for i, source in enumerate(evaluable):
        neighbors = sorted(
            (j for j in range(len(evaluable)) if j != i),
            key=lambda j: (
                (source.candidate.x1 - evaluable[j].candidate.x1) ** 2
                + (source.candidate.x2 - evaluable[j].candidate.x2) ** 2,
                evaluable[j].candidate_sequence,
            ),
        )[:3]
        for j in neighbors:
            pairs.add((min(i, j), max(i, j)))
    points: list[BoundaryPoint] = []
    for i, j in sorted(pairs):
        left, right = evaluable[i], evaluable[j]
        a, b = rank[left.classification], rank[right.classification]
        if abs(a - b) != 1:
            continue
        name = "SAFE_WARNING" if min(a, b) == 0 else "WARNING_FAILURE"
        midpoint = (
            (left.candidate.x1 + right.candidate.x1) / 2,
            (left.candidate.x2 + right.candidate.x2) / 2,
        )
        if not any(p.transition == name and (p.x1, p.x2) == midpoint for p in points):
            points.append(BoundaryPoint(midpoint[0], midpoint[1], name))
    return BoundaryEstimate(
        "boundary-point-cloud-v1",
        "observed-local-neighbor-midpoints-v2",
        tuple(o.candidate_sequence for o in evaluable),
        tuple(points),
    )


def estimate_probability_boundary(
    candidates: Sequence[Candidate],
    probabilities: Sequence[Sequence[float]],
    input_candidate_sequences: Sequence[int],
    max_points_per_transition: int = 32,
) -> BoundaryEstimate:
    """Project GP adjacent-class probability mass into the common boundary point format."""
    if len(candidates) != len(probabilities):
        raise ValueError("candidate and probability counts must match")
    if max_points_per_transition < 1:
        raise ValueError("max_points_per_transition must be positive")
    transitions = (
        ("SAFE_WARNING", 0, 1),
        ("WARNING_FAILURE", 1, 2),
    )
    points: list[BoundaryPoint] = []
    for name, left_index, right_index in transitions:
        scored = []
        for candidate, row in zip(candidates, probabilities, strict=True):
            if len(row) != 3 or any(value < 0 or value > 1 for value in row):
                raise ValueError("probabilities must contain three values in [0,1]")
            scored.append((row[left_index] * row[right_index], candidate))
        for score, candidate in sorted(scored, key=lambda item: (-item[0], item[1].x1, item[1].x2))[
            :max_points_per_transition
        ]:
            points.append(BoundaryPoint(candidate.x1, candidate.x2, name, float(score)))
    return BoundaryEstimate(
        "boundary-point-cloud-v1",
        "gpc-adjacent-class-probability-v1",
        tuple(input_candidate_sequences),
        tuple(points),
    )


def diagnostic_symmetric_nearest_distance(
    estimate: BoundaryEstimate, reference: dict[str, list[tuple[float, float]]]
) -> float | None:
    """Synthetic descriptive symmetric nearest-point distance; not the approved RQ-02 metric."""
    distances: list[float] = []
    for name, ref_points in reference.items():
        est_points = estimate.contours.get(name, ())
        if not ref_points or not est_points:
            return None
        distances.extend(
            min(hypot(a[0] - b[0], a[1] - b[1]) for b in est_points) for a in ref_points
        )
        distances.extend(
            min(hypot(a[0] - b[0], a[1] - b[1]) for b in ref_points) for a in est_points
        )
    return sum(distances) / len(distances) if distances else None
