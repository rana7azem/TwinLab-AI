from __future__ import annotations

import random
from collections.abc import Iterator
from math import ceil

import numpy as np
from scipy.stats import qmc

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


def _scale_unit_design(points: np.ndarray, space: ParameterSpace) -> Iterator[Candidate]:
    x1_min, x1_max = space.x1_bounds
    x2_min, x2_max = space.x2_bounds
    for x1, x2 in points:
        yield Candidate(
            x1_min + float(x1) * (x1_max - x1_min),
            x2_min + float(x2) * (x2_max - x2_min),
        )


def sobol_candidates(
    space: ParameterSpace, budget: int, seed: int
) -> tuple[tuple[Candidate, ...], int]:
    """Generate a scrambled Sobol design and return its requested prefix and design size.

    The engine generates the smallest complete power-of-two design that can supply the
    requested budget. A truncated prefix is reproducible but does not retain every
    balance guarantee of a complete power-of-two design.
    """
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 1:
        raise ValueError("budget must be a positive integer")
    exponent = (budget - 1).bit_length()
    generated_size = 1 << exponent
    engine = qmc.Sobol(d=2, scramble=True, rng=np.random.default_rng(seed))
    design = engine.random_base2(exponent)
    points = tuple(_scale_unit_design(design[:budget], space))
    return points, generated_size


def latin_hypercube_candidates(
    space: ParameterSpace, budget: int, seed: int
) -> tuple[Candidate, ...]:
    """Generate one standard scrambled LHS design for the complete requested budget."""
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 1:
        raise ValueError("budget must be a positive integer")
    engine = qmc.LatinHypercube(d=2, scramble=True, rng=np.random.default_rng(seed))
    return tuple(_scale_unit_design(engine.random(n=budget), space))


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
