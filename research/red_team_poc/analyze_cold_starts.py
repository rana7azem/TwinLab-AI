"""Compare label-blind spatial warm-up designs; labels are inspected only after selection."""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.modules.agents.red_team.algorithms.acquisition import (
    PredictiveUncertaintySampling,
)
from app.modules.agents.red_team.algorithms.gpc import GaussianProcessSearchStrategy
from app.modules.agents.red_team.algorithms.sampling import grid_candidates
from app.modules.agents.red_team.domain import Candidate, Classification, ParameterSpace
from app.modules.agents.red_team.infrastructure.synthetic.oracle import (
    SyntheticNonlinearOracle,
    SyntheticOracle,
)

SEEDS = (17, 23, 41, 53, 67)
CLASS_ORDER = (Classification.SAFE, Classification.WARNING, Classification.FAILURE)


def lhs_points(
    pool: tuple[Candidate, ...], seed: int, count: int = 12
) -> list[Candidate]:
    rng = random.Random(seed)
    x_order = list(range(count))
    y_order = list(range(count))
    rng.shuffle(x_order)
    rng.shuffle(y_order)
    selected = []
    available = list(pool)
    for i in range(count):
        target = Candidate(
            (x_order[i] + rng.random()) / count, (y_order[i] + rng.random()) / count
        )
        point = min(
            available,
            key=lambda p: (
                (p.x1 - target.x1) ** 2 + (p.x2 - target.x2) ** 2,
                p.x1,
                p.x2,
            ),
        )
        selected.append(point)
        available.remove(point)
    return selected


def maximin_extend(
    pool: list[Candidate], selected: list[Candidate], count: int
) -> list[Candidate]:
    remaining = [
        point for point in pool if point.key() not in {p.key() for p in selected}
    ]
    while len(selected) < count:
        point = max(
            remaining,
            key=lambda p: (
                min((p.x1 - q.x1) ** 2 + (p.x2 - q.x2) ** 2 for q in selected),
                -p.x1,
                -p.x2,
            ),
        )
        selected.append(point)
        remaining.remove(point)
    return selected


def designs(pool: tuple[Candidate, ...], seed: int) -> dict[str, list[Candidate]]:
    latin = lhs_points(pool, seed)
    coarse = [
        min(pool, key=lambda p: ((p.x1 - x / 4) ** 2 + (p.x2 - y / 4) ** 2, p.x1, p.x2))
        for x in range(5)
        for y in range(5)
    ]
    coarse = list({p.key(): p for p in coarse}.values())
    empty = []
    # Match the existing strategy's center-first, then maximin coordinate-only rule.
    strategy = GaussianProcessSearchStrategy(
        ParameterSpace(), seed, PredictiveUncertaintySampling()
    )
    first = strategy._space_filling_choice(pool, empty)
    maximin = maximin_extend(list(pool), [first], 12)
    coarse_center = min(
        coarse, key=lambda p: ((p.x1 - 0.5) ** 2 + (p.x2 - 0.5) ** 2, p.x1, p.x2)
    )
    coarse_order = maximin_extend(coarse.copy(), [coarse_center], min(12, len(coarse)))
    return {
        "maximin": maximin,
        "stratified_latin_hypercube": latin,
        "coarse_grid": coarse_order,
        "hybrid_lhs8_then_maximin": maximin_extend(list(pool), latin[:8], 12),
    }


def main() -> None:
    space = ParameterSpace()
    pool = tuple(grid_candidates(space, 400, (20, 20)))
    results = []
    for benchmark, oracle_type in (
        ("linear", SyntheticOracle),
        ("nonlinear", SyntheticNonlinearOracle),
    ):
        for seed in SEEDS:
            oracle = oracle_type(seed=seed)
            for name, points in designs(pool, seed).items():
                counts = {label.value: 0 for label in CLASS_ORDER}
                threshold = None
                for sequence, point in enumerate(points, start=1):
                    # The design above is fixed without labels. Oracle results are read only here.
                    label = oracle.evaluate(point)
                    counts[label.value] += 1
                    if (
                        threshold is None
                        and sequence >= 12
                        and min(counts.values()) >= 2
                    ):
                        threshold = sequence
                results.append(
                    {
                        "benchmark": benchmark,
                        "seed": seed,
                        "design": name,
                        "first_12_class_counts": dict(counts),
                        "first_reliability_eligible_sequence": threshold,
                    }
                )
    output = ROOT / "research/red_team_poc/results/cold_start_comparison_v1.json"
    output.write_text(
        json.dumps(
            {
                "provenance": "SYNTHETIC_LABEL_BLIND_DESIGN_COMPARISON",
                "candidate_pool": "20x20 fixed grid",
                "paired_seeds": list(SEEDS),
                "eligibility": "at least 12 observations and at least 2 per class",
                "selection_used_oracle_labels": False,
                "results": results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(output)


if __name__ == "__main__":
    main()
