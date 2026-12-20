from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "research" / "red_team_poc" / "results" / "adaptive_extension_pilot_v1"
OUTPUT = (
    ROOT
    / "research"
    / "red_team_poc"
    / "visualization"
    / "outputs"
    / "03_adaptive_extension"
    / "pilot"
)
STRATEGIES = (
    "random",
    "grid",
    "sobol",
    "latin_hypercube",
    "gpc_uncertainty",
    "gpc_boundary",
    "rf_uncertainty",
    "rf_boundary",
    "adaptive_boundary_refinement",
)


def load_trials() -> list[dict]:
    trials = []
    for summary in PILOT.rglob("*-summary.json"):
        content = json.loads(summary.read_text(encoding="utf-8"))
        for trial in content["results"]:
            trials.append(trial)
    return trials


def mean(values: list[float]) -> float | None:
    return statistics.mean(values) if values else None


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    trials = load_trials()
    rows = []
    for benchmark in ("linear", "nonlinear"):
        for budget in (20, 40, 60):
            for strategy in STRATEGIES:
                cell = [
                    trial
                    for trial in trials
                    if trial["strategy"] == strategy
                    and trial["budget"] == budget
                    and trial["benchmark_version"]
                    == ("synthetic-2d-v1" if benchmark == "linear" else "synthetic-nonlinear-2d-v1")
                ]
                errors = [
                    trial["diagnostic"]
                    for trial in cell
                    if trial["diagnostic"] is not None
                ]
                holdout = [
                    trial["holdout_metrics"]
                    for trial in cell
                    if isinstance(trial.get("holdout_metrics"), dict)
                ]
                macro = [
                    item["macro_f1"] for item in holdout if isinstance(item.get("macro_f1"), (int, float))
                ]
                balanced = [
                    item["balanced_accuracy"]
                    for item in holdout
                    if isinstance(item.get("balanced_accuracy"), (int, float))
                ]
                rows.append({
                    "benchmark": benchmark,
                    "budget": budget,
                    "strategy": strategy,
                    "mean_common_boundary_error": mean(errors),
                    "median_common_boundary_error": statistics.median(errors) if errors else None,
                    "common_boundary_error_sd": statistics.stdev(errors) if len(errors) > 1 else None,
                    "valid_metric_count": len(errors),
                    "missing_metric_count": len(cell) - len(errors),
                    "macro_f1_mean": mean(macro),
                    "balanced_accuracy_mean": mean(balanced),
                    "runtime_mean_seconds": mean(
                        [
                            sum(trial["runtime_seconds"].values())
                            for trial in cell
                            if isinstance(trial.get("runtime_seconds"), dict)
                        ]
                    ),
                    "failed_attempt_count": sum(trial.get("failed_executions", 0) for trial in cell),
                    "not_evaluable_count": sum(trial.get("not_evaluable_observations", 0) for trial in cell),
                })

    fieldnames = list(rows[0]) if rows else []
    with (OUTPUT / "pilot_complete_summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    (OUTPUT / "pilot_complete_summary.json").write_text(
        json.dumps({"pilot": str(PILOT), "rows": rows}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Analyzed {len(trials)} pilot trials into {len(rows)} benchmark-budget-strategy rows")


if __name__ == "__main__":
    main()
