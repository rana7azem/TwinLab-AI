"""Summarize versioned five-seed reliability pilots with paired descriptive intervals."""

from __future__ import annotations

import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "research/red_team_poc/results/gpc_reliability_v4_pilot"
SEEDS = (17, 23, 41, 53, 67)
STRATEGIES = ("random", "grid", "gpc_uncertainty", "gpc_boundary")
METRICS = (
    "boundary_diagnostic_error",
    "macro_f1",
    "balanced_accuracy",
    "safe_recall",
    "warning_recall",
    "failure_recall",
    "log_loss",
    "multiclass_brier_score",
    "budget_consumed",
    "runtime_seconds_total",
    "convergence_warning_count",
    "training_safe",
    "training_warning",
    "training_failure",
)


def flatten(record: dict) -> dict:
    holdout = record["holdout_metrics"]
    counts = record["model_configuration"]["training_class_counts"]
    return {
        "boundary_diagnostic_error": record["boundary_diagnostic_error"],
        "macro_f1": holdout.get("macro_f1"),
        "balanced_accuracy": holdout.get("balanced_accuracy"),
        "safe_recall": holdout.get("per_class_recall", {}).get("SAFE"),
        "warning_recall": holdout.get("per_class_recall", {}).get("WARNING"),
        "failure_recall": holdout.get("per_class_recall", {}).get("FAILURE"),
        "log_loss": holdout.get("log_loss"),
        "multiclass_brier_score": holdout.get("multiclass_brier_score"),
        "budget_consumed": record["budget_consumed"],
        "runtime_seconds_total": record["runtime_seconds"]["total"],
        "convergence_warning_count": record["convergence_warning_count"],
        "training_safe": counts.get("SAFE", 0),
        "training_warning": counts.get("WARNING", 0),
        "training_failure": counts.get("FAILURE", 0),
    }


def summary(values: list[float]) -> dict:
    quartiles = (
        statistics.quantiles(values, n=4, method="inclusive")
        if len(values) > 1
        else [None] * 3
    )
    return {
        "n_valid": len(values),
        "mean": statistics.mean(values) if values else None,
        "sample_sd": statistics.stdev(values) if len(values) > 1 else None,
        "median": statistics.median(values) if values else None,
        "q1": quartiles[0],
        "q3": quartiles[2],
        "iqr": quartiles[2] - quartiles[0] if values and len(values) > 1 else None,
    }


def main() -> None:
    output = {}
    for benchmark in ("linear", "nonlinear"):
        for budget in (20, 40, 60):
            study = f"reliability_v4_budget{budget}"
            records = {}
            for strategy in STRATEGIES:
                records[strategy] = {}
                for seed in SEEDS:
                    path = (
                        RESULTS
                        / benchmark
                        / study
                        / f"{strategy}-seed{seed}-metrics.json"
                    )
                    records[strategy][seed] = json.loads(
                        path.read_text(encoding="utf-8")
                    )
            trial_summary = {}
            for strategy in STRATEGIES:
                flattened = {
                    seed: flatten(record) for seed, record in records[strategy].items()
                }
                strategy_summary = {}
                for metric in METRICS:
                    values = [
                        row[metric]
                        for row in flattened.values()
                        if isinstance(row.get(metric), int | float)
                    ]
                    result = summary(values)
                    paired = None
                    if strategy != "grid":
                        pairs = [
                            flattened[seed][metric]
                            - flatten(records["grid"][seed])[metric]
                            for seed in SEEDS
                            if isinstance(flattened[seed].get(metric), int | float)
                            and isinstance(
                                flatten(records["grid"][seed]).get(metric), int | float
                            )
                        ]
                        paired = summary(pairs)
                        if len(pairs) == 5:
                            radius = 2.776 * paired["sample_sd"] / (len(pairs) ** 0.5)
                            paired["t_95_ci"] = [
                                paired["mean"] - radius,
                                paired["mean"] + radius,
                            ]
                        paired["interpretation"] = (
                            f"exploratory paired t interval; n={len(pairs)}"
                        )
                    strategy_summary[metric] = {
                        **result,
                        "paired_difference_vs_grid": paired,
                    }
                trial_summary[strategy] = strategy_summary
            output[f"{benchmark}_budget_{budget}"] = {
                "paired_seeds": list(SEEDS),
                "valid_trial_counts": {
                    strategy: {
                        metric: trial_summary[strategy][metric]["n_valid"]
                        for metric in METRICS
                    }
                    for strategy in STRATEGIES
                },
                "results": trial_summary,
            }
    (RESULTS / "pilot_summary.json").write_text(
        json.dumps(output, indent=2), encoding="utf-8"
    )
    lines = [
        "# GPC reliability v4 pilot summary",
        "",
        "Synthetic paired five-seed pilot; 95% paired t intervals are exploratory and not confirmatory.",
        "",
        "| Benchmark | Budget | Strategy | Metric | n | Mean | SD | Median | IQR | Paired Δ vs Grid (95% t CI) |",
        "|---|---:|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key, block in output.items():
        benchmark, _, budget = key.rsplit("_", 2)
        for strategy in STRATEGIES:
            for metric in METRICS:
                row = block["results"][strategy][metric]
                paired = row["paired_difference_vs_grid"]
                delta = "—"
                if paired:
                    ci = paired.get("t_95_ci")
                    delta = (
                        f"{paired['mean']:.4g} [{ci[0]:.4g}, {ci[1]:.4g}]"
                        if ci
                        else f"{paired['mean']:.4g}"
                    )
                fmt = lambda value: "—" if value is None else f"{value:.4g}"
                lines.append(
                    f"| {benchmark} | {budget} | {strategy} | {metric} | {row['n_valid']} | "
                    f"{fmt(row['mean'])} | {fmt(row['sample_sd'])} | {fmt(row['median'])} | "
                    f"{fmt(row['iqr'])} | {delta} |"
                )
    (RESULTS / "pilot_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
