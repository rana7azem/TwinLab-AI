"""Seed-aware summaries derived from the final trial table."""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median, stdev
from typing import Any

from .validation import BENCHMARKS, BUDGETS, STRATEGIES


@dataclass(frozen=True)
class Summary:
    n_valid: int
    mean: float | None
    sample_sd: float | None
    median: float | None


def select_trials(
    trials: list[dict[str, Any]],
    *,
    benchmark: str | None = None,
    budget: int | None = None,
    strategy: str | None = None,
) -> list[dict[str, Any]]:
    return [
        row for row in trials
        if (benchmark is None or row["benchmark"] == benchmark)
        and (budget is None or row["budget"] == budget)
        and (strategy is None or row["strategy"] == strategy)
    ]


def summarize(values: list[float | None]) -> Summary:
    valid = [value for value in values if value is not None]
    if not valid:
        return Summary(0, None, None, None)
    return Summary(
        n_valid=len(valid),
        mean=sum(valid) / len(valid),
        sample_sd=stdev(valid) if len(valid) > 1 else 0.0,
        median=median(valid),
    )


def metric_values(
    trials: list[dict[str, Any]], benchmark: str, budget: int, strategy: str, metric: str
) -> list[float | None]:
    matching = sorted(
        select_trials(trials, benchmark=benchmark, budget=budget, strategy=strategy),
        key=lambda row: row["seed"],
    )
    return [row.get(metric) for row in matching]


def class_recall_values(
    metrics_by_key: dict[tuple[str, int, str, int], dict[str, Any]],
    benchmark: str,
    budget: int,
    strategy: str,
    class_name: str,
) -> list[float | None]:
    values = []
    for seed in sorted({key[3] for key in metrics_by_key if key[:3] == (benchmark, budget, strategy)}):
        item = metrics_by_key[(benchmark, budget, strategy, seed)].get("holdout_metrics", {})
        values.append(item.get("per_class_recall", {}).get(class_name))
    return values


def grouped_trial_metrics(data: Any, metric: str) -> dict[tuple[str, int, str], Summary]:
    return {
        (benchmark, budget, strategy): summarize(
            metric_values(data.trials, benchmark, budget, strategy, metric)
        )
        for benchmark in BENCHMARKS
        for budget in BUDGETS
        for strategy in STRATEGIES
    }
