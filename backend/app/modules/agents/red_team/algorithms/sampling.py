from __future__ import annotations

import random
from collections.abc import Iterator
from math import ceil

from app.modules.agents.red_team.domain import Candidate, ParameterSpace


def random_candidates(space: ParameterSpace, seed: int) -> Iterator[Candidate]:
    rng = random.Random(seed)
    while True:
        yield Candidate(
            rng.uniform(*space.x1_bounds),
            rng.uniform(*space.x2_bounds),
        )


def grid_candidates(
    space: ParameterSpace,
    budget: int,
    resolution: tuple[int, int] | None = None,
) -> Iterator[Candidate]:
    """Yield a bounded Cartesian grid, maximin-truncated when its resolution exceeds budget.

    With no explicit resolution, choose the smallest square lattice containing at least
    ``budget`` points. Truncation starts at the lower-left point and repeatedly chooses
    the point farthest from the already selected set in normalized coordinate space;
    ties use row-major order. The historical 64-point default remains the same 8x8 grid.
    """
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 1:
        raise ValueError("budget must be a positive integer")
    if resolution is None:
        side = max(1, ceil(budget**0.5))
        nx, ny = side, side
    else:
        if len(resolution) != 2 or any(
            isinstance(n, bool) or not isinstance(n, int) or n < 1 for n in resolution
        ):
            raise ValueError("resolution must contain two positive integers")
        nx, ny = resolution
    points = [
        Candidate(
            space.x1_bounds[0] + (space.x1_bounds[1] - space.x1_bounds[0]) * i / max(1, nx - 1),
            space.x2_bounds[0] + (space.x2_bounds[1] - space.x2_bounds[0]) * j / max(1, ny - 1),
        )
        for i in range(nx)
        for j in range(ny)
    ]
    if budget < len(points):
        points = _maximin_subset(points, budget, space)
    yield from points


def _maximin_subset(points: list[Candidate], count: int, space: ParameterSpace) -> list[Candidate]:
    if count <= 0:
        return []
    selected = [0]
    while len(selected) < count:

        def distance_to_selected(index: int) -> float:
            candidate = points[index]
            x1 = (candidate.x1 - space.x1_bounds[0]) / (space.x1_bounds[1] - space.x1_bounds[0])
            x2 = (candidate.x2 - space.x2_bounds[0]) / (space.x2_bounds[1] - space.x2_bounds[0])
            return min(
                (
                    x1
                    - (points[j].x1 - space.x1_bounds[0])
                    / (space.x1_bounds[1] - space.x1_bounds[0])
                )
                ** 2
                + (
                    x2
                    - (points[j].x2 - space.x2_bounds[0])
                    / (space.x2_bounds[1] - space.x2_bounds[0])
                )
                ** 2
                for j in selected
            )

        available = (i for i in range(len(points)) if i not in selected)
        best = max(available, key=lambda i: (distance_to_selected(i), -i))
        selected.append(best)
    return [points[i] for i in selected]
