from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STUDIES = {
    "original": ROOT / "research" / "red_team_poc" / "results" / "final_30_paired_seed_v1",
    "space_filling": ROOT / "research" / "red_team_poc" / "results" / "space_filling_extension_v1",
    "adaptive": ROOT / "research" / "red_team_poc" / "results" / "adaptive_extension_v1",
}
OUTPUT = (
    ROOT
    / "research"
    / "red_team_poc"
    / "visualization"
    / "outputs"
    / "04_combined_nine_strategy_analysis"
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


def optional_float(value: object) -> float | None:
    if value in (None, ""):
        return None
    result = float(value)
    return result if result == result else None


def load_original(name: str) -> list[dict]:
    path = STUDIES[name] / "final_trials.csv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    return [
        {
            "benchmark": row["benchmark"],
            "budget": int(row["budget"]),
            "strategy": row["strategy"],
            "seed": int(row["seed"]),
            "common_boundary_error": optional_float(row.get("common_boundary_error")),
            "macro_f1": optional_float(row.get("macro_f1")),
            "balanced_accuracy": optional_float(row.get("balanced_accuracy")),
            "runtime": optional_float(row.get("runtime_total_seconds")),
        }
        for row in rows
    ]


def load_adaptive() -> list[dict]:
    rows = []
    for summary in (STUDIES["adaptive"]).rglob("*-summary.json"):
        content = json.loads(summary.read_text(encoding="utf-8"))
        for trial in content.get("results", []):
            benchmark = (
                "linear"
                if trial["benchmark_version"] == "synthetic-2d-v1"
                else "nonlinear"
            )
            holdout = trial.get("holdout_metrics") or {}
            rows.append({
                "benchmark": benchmark,
                "budget": trial["budget"],
                "strategy": trial["strategy"],
                "seed": trial["seed"],
                "common_boundary_error": optional_float(trial.get("diagnostic")),
                "macro_f1": optional_float(holdout.get("macro_f1")),
                "balanced_accuracy": optional_float(holdout.get("balanced_accuracy")),
                "runtime": None,
            })
    return rows


def summarize(values: list[float]) -> dict[str, object]:
    if not values:
        return {"mean": None, "median": None, "sd": None, "valid": 0}
    return {
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "sd": statistics.stdev(values) if len(values) > 1 else 0.0,
        "valid": len(values),
    }


def main() -> None:
    rows = load_original("original") + load_original("space_filling") + load_adaptive()
    data = []
    for benchmark in ("linear", "nonlinear"):
        for budget in (20, 40, 60):
            for strategy in STRATEGIES:
                cell = [
                    row for row in rows
                    if row["benchmark"] == benchmark
                    and row["budget"] == budget
                    and row["strategy"] == strategy
                ]
                errors = [
                    row["common_boundary_error"]
                    for row in cell
                    if row["common_boundary_error"] is not None
                ]
                macro = [
                    row["macro_f1"] for row in cell
                    if row["macro_f1"] is not None
                ]
                balanced = [
                    row["balanced_accuracy"] for row in cell
                    if row["balanced_accuracy"] is not None
                ]
                data.append({
                    "benchmark": benchmark,
                    "budget": budget,
                    "strategy": strategy,
                    "common_boundary_error": summarize(errors),
                    "macro_f1": summarize(macro),
                    "balanced_accuracy": summarize(balanced),
                    "trial_count": len(cell),
                })

    for category in (
        "01_sampling_and_coverage",
        "02_boundary_discovery",
        "03_classification_performance",
        "04_statistical_comparison",
        "05_computational_efficiency",
        "data",
        "reports",
    ):
        (OUTPUT / category).mkdir(parents=True, exist_ok=True)
    (OUTPUT / "data" / "nine_strategy_summary.json").write_text(
        json.dumps({"trial_count": len(rows), "rows": data}, indent=2) + "\n",
        encoding="utf-8",
    )
    fieldnames = (
        "benchmark",
        "budget",
        "strategy",
        "trial_count",
        "common_boundary_error_mean",
        "common_boundary_error_median",
        "common_boundary_error_sd",
        "common_boundary_error_valid",
        "macro_f1_mean",
        "balanced_accuracy_mean",
    )
    with (OUTPUT / "data" / "nine_strategy_summary.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        for row in data:
            writer.writerow({
                "benchmark": row["benchmark"],
                "budget": row["budget"],
                "strategy": row["strategy"],
                "trial_count": row["trial_count"],
                "common_boundary_error_mean": row["common_boundary_error"]["mean"],
                "common_boundary_error_median": row["common_boundary_error"]["median"],
                "common_boundary_error_sd": row["common_boundary_error"]["sd"],
                "common_boundary_error_valid": row["common_boundary_error"]["valid"],
                "macro_f1_mean": row["macro_f1"]["mean"],
                "balanced_accuracy_mean": row["balanced_accuracy"]["mean"],
            })
    print(f"Combined {len(rows)} main-study trials")


if __name__ == "__main__":
    main()
