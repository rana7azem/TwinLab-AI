"""Paired, explicitly exploratory contrasts for the frozen study."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from scipy.stats import t

from .aggregation import select_trials
from .validation import BENCHMARKS, BUDGETS, SEEDS, STRATEGIES


@dataclass(frozen=True)
class PairedContrast:
    benchmark: str
    budget: int
    strategy: str
    baseline: str
    n_pairs: int
    mean_difference: float | None
    lower_95: float | None
    upper_95: float | None
    differences: tuple[tuple[int, float], ...]


def paired_differences(
    trials: list[dict[str, Any]],
    *,
    benchmark: str,
    budget: int,
    strategy: str,
    baseline: str,
    metric: str = "common_boundary_error",
) -> PairedContrast:
    selected = select_trials(trials, benchmark=benchmark, budget=budget)
    by_key = {(row["strategy"], row["seed"]): row[metric] for row in selected}
    pairs = []
    for seed in SEEDS:
        left = by_key.get((strategy, seed))
        right = by_key.get((baseline, seed))
        if left is not None and right is not None:
            pairs.append((seed, float(left) - float(right)))
    if not pairs:
        return PairedContrast(benchmark, budget, strategy, baseline, 0, None, None, None, ())
    values = [value for _, value in pairs]
    mean = sum(values) / len(values)
    if len(values) < 2:
        lower = upper = None
    else:
        sample_sd = (sum((x - mean) ** 2 for x in values) / (len(values) - 1)) ** 0.5
        half_width = float(t.ppf(0.975, df=len(values) - 1)) * sample_sd / len(values) ** 0.5
        lower, upper = mean - half_width, mean + half_width
    return PairedContrast(benchmark, budget, strategy, baseline, len(pairs), mean, lower, upper, tuple(pairs))


def all_vs_grid(trials: list[dict[str, Any]], metric: str = "common_boundary_error") -> list[PairedContrast]:
    return [
        paired_differences(
            trials,
            benchmark=benchmark,
            budget=budget,
            strategy=strategy,
            baseline="grid",
            metric=metric,
        )
        for benchmark in BENCHMARKS
        for budget in BUDGETS
        for strategy in STRATEGIES
        if strategy != "grid"
    ]
