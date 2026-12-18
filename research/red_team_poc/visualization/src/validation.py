"""Validation helpers for the immutable final-study record."""

from __future__ import annotations

from collections import Counter
from itertools import product
from pathlib import Path
from typing import Any

BENCHMARKS = ("linear", "nonlinear")
STRATEGIES = ("random", "grid", "gpc_uncertainty", "gpc_boundary")
BUDGETS = (20, 40, 60)
SEEDS = tuple(range(202801, 202831))
STUDY_STATUS = "Internal synthetic development study — formal research protocol approval pending."


def expected_trial_keys(
    benchmarks: tuple[str, ...] = BENCHMARKS,
    strategies: tuple[str, ...] = STRATEGIES,
    budgets: tuple[int, ...] = BUDGETS,
    seeds: tuple[int, ...] = SEEDS,
) -> set[tuple[str, int, str, int]]:
    return set(product(benchmarks, budgets, strategies, seeds))


def validate_manifest(manifest: dict[str, Any]) -> None:
    expected = {
        "study": "final_30_paired_seed_v1",
        "study_status": STUDY_STATUS,
        "status": "COMPLETE",
        "planned_trials": 720,
        "completed_trials": 720,
        "benchmarks": list(BENCHMARKS),
        "strategies": list(STRATEGIES),
        "budgets": list(BUDGETS),
        "seeds": list(SEEDS),
    }
    for field, value in expected.items():
        if manifest.get(field) != value:
            raise ValueError(f"manifest {field!r} does not match the frozen study: {manifest.get(field)!r}")
    expected_cells = {f"{benchmark}/budget_{budget}" for benchmark, budget in product(BENCHMARKS, BUDGETS)}
    if set(manifest.get("completed_cells", ())) != expected_cells:
        raise ValueError("manifest completed_cells does not contain the six expected study cells")


def validate_trial_inventory(
    keys: list[tuple[str, int, str, int]],
    expected: set[tuple[str, int, str, int]] | None = None,
) -> None:
    """Reject missing, duplicate, or unexpected trial identities."""
    expected = expected if expected is not None else expected_trial_keys()
    counts = Counter(keys)
    duplicates = sorted(key for key, count in counts.items() if count > 1)
    missing = sorted(expected - counts.keys())
    unexpected = sorted(counts.keys() - expected)
    if duplicates or missing or unexpected:
        details = []
        if duplicates:
            details.append(f"duplicate trials: {duplicates[:5]}")
        if missing:
            details.append(f"missing trials: {missing[:5]}")
        if unexpected:
            details.append(f"unexpected trials: {unexpected[:5]}")
        raise ValueError("; ".join(details))


def trial_key(record: dict[str, Any]) -> tuple[str, int, str, int]:
    try:
        return (
            str(record["benchmark"]),
            int(record["budget"]),
            str(record["strategy"]),
            int(record["seed"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"trial has an invalid identity: {record!r}") from exc


def expected_artifact_paths(
    root: Path, key: tuple[str, int, str, int]
) -> dict[str, Path]:
    benchmark, budget, strategy, seed = key
    cell = root / benchmark / f"budget_{budget}"
    stem = f"{strategy}-seed{seed}"
    return {
        "metrics": cell / f"{stem}-metrics.json",
        "workflow": cell / f"{stem}-workflow.json",
        "candidate_csv": cell / f"{stem}.csv",
        "svg": cell / f"{stem}.svg",
    }
