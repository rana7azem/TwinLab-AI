from __future__ import annotations

import csv
import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from research.red_team_poc.holdout import boundary_comparison

ORIGINAL = ROOT / "research" / "red_team_poc" / "results" / "final_30_paired_seed_v1"
SPACE = ROOT / "research" / "red_team_poc" / "results" / "space_filling_extension_v1"
ADAPTIVE = ROOT / "research" / "red_team_poc" / "results" / "adaptive_extension_v1"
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


def mean(values: list[float]) -> float | None:
    return statistics.mean(values) if values else None


def median(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def sd(values: list[float]) -> float | None:
    return statistics.stdev(values) if len(values) > 1 else (0.0 if len(values) == 1 else None)


def optional_float(value: object) -> float | None:
    if value in (None, ""):
        return None
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def load_existing(root: Path) -> list[dict]:
    rows = []
    for summary in root.rglob("*-metrics.json"):
        metrics = json.loads(summary.read_text(encoding="utf-8"))
        holdout = metrics.get("holdout_metrics") or {}
        recalls = holdout.get("per_class_recall") or {}
        discovery = metrics.get("common_transition_discovery") or {}
        rows.append({
            "benchmark": metrics["benchmark"],
            "budget": int(metrics["budget"]),
            "strategy": metrics["strategy"],
            "seed": int(metrics["seed"]),
            "common_boundary_error": optional_float(metrics.get("common_boundary_error")),
            "both_transitions_discovered": discovery.get("both_transitions_discovered"),
            "macro_f1": optional_float(holdout.get("macro_f1")),
            "balanced_accuracy": optional_float(holdout.get("balanced_accuracy")),
            "safe_recall": optional_float(recalls.get("SAFE")),
            "warning_recall": optional_float(recalls.get("WARNING")),
            "failure_recall": optional_float(recalls.get("FAILURE")),
            "runtime": optional_float(metrics.get("runtime_seconds", {}).get("total")),
            "holdout_runtime": optional_float(
                metrics.get("runtime_seconds", {}).get("final_holdout_scoring")
            ),
            "convergence_warnings": metrics.get("convergence_warning_count"),
            "failed_attempts": metrics.get("failed_executions"),
            "not_evaluable": metrics.get("not_evaluable_observations"),
            "warmup_attempts": metrics.get("warmup_attempts"),
            "adaptive_attempts": metrics.get("adaptive_attempts"),
        })
    return rows


def load_adaptive() -> list[dict]:
    rows = []
    for workflow_path in ADAPTIVE.rglob("automated-*.json"):
        if "summary" in workflow_path.name:
            continue
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        config = workflow["config"]
        benchmark = "linear" if config["benchmark_version"] == "synthetic-2d-v1" else "nonlinear"
        error = None
        try:
            observations = workflow["observations"]
            estimate = workflow["boundary_estimate"]
            from app.modules.agents.red_team.domain import (
                Candidate,
                Classification,
                Observation,
            )
            converted = [
                Observation(
                    int(item["candidate_sequence"]),
                    Candidate(float(item["candidate"]["x1"]), float(item["candidate"]["x2"])),
                    Classification(item["classification"]),
                    str(item["evaluator_version"]),
                )
                for item in observations
            ]
            scores = boundary_comparison(converted, estimate, config["benchmark_version"])
            error = scores["common_boundary_error"]
            discovery = {
                "both_transitions_discovered": (
                    scores["common_transition_discovery"]["both_transitions_discovered"]
                )
            }
        except (KeyError, TypeError, ValueError, RuntimeError):
            discovery = {}
        summary_paths = list((workflow_path.parent).glob("benchmark-summary.json"))
        holdout = {}
        if summary_paths:
            summary = json.loads(summary_paths[0].read_text(encoding="utf-8"))
            trial = next(
                (
                    item for item in summary["results"]
                    if item["strategy"] == config["strategy"]
                    and item["seed"] == config["seed"]
                    and item["budget"] == config["budget"]
                ),
                {},
            )
            holdout = trial.get("holdout_metrics") or {}
        recalls = holdout.get("per_class_recall") or {}
        candidates = workflow["candidates"]
        completed = sum(candidate["budget_consumed"] for candidate in candidates)
        failed = sum(
            candidate["budget_consumed"] and candidate["execution_status"] != "COMPLETED"
            for candidate in candidates
        )
        not_evaluable = sum(
            item["classification"] == "NOT_EVALUABLE"
            for item in workflow["observations"]
        )
        adaptive = sum(
            candidate.get("strategy_metadata", {}).get("cold_start") is False
            for candidate in candidates
        )
        rows.append({
            "benchmark": benchmark,
            "budget": int(config["budget"]),
            "strategy": config["strategy"],
            "seed": int(config["seed"]),
            "common_boundary_error": error,
            "both_transitions_discovered": discovery.get("both_transitions_discovered"),
            "macro_f1": optional_float(holdout.get("macro_f1")),
            "balanced_accuracy": optional_float(holdout.get("balanced_accuracy")),
            "safe_recall": optional_float(recalls.get("SAFE")),
            "warning_recall": optional_float(recalls.get("WARNING")),
            "failure_recall": optional_float(recalls.get("FAILURE")),
            "runtime": None,
            "holdout_runtime": None,
            "convergence_warnings": None,
            "failed_attempts": failed,
            "not_evaluable": not_evaluable,
            "warmup_attempts": (
                completed - adaptive if config["strategy"] != "adaptive_boundary_refinement" else None
            ),
            "adaptive_attempts": adaptive if config["strategy"] != "adaptive_boundary_refinement" else None,
        })
    return rows


def main() -> None:
    rows = load_existing(ORIGINAL) + load_existing(SPACE) + load_adaptive()
    report_rows = []
    for benchmark in ("linear", "nonlinear"):
        for budget in (20, 40, 60):
            for strategy in STRATEGIES:
                cell = [
                    row for row in rows
                    if row["benchmark"] == benchmark
                    and row["budget"] == budget
                    and row["strategy"] == strategy
                ]
                def values(field: str, current=cell) -> list[float]:
                    return [
                        value for row in current
                        if (value := row[field]) is not None
                    ]
                error = values("common_boundary_error")
                macro = values("macro_f1")
                balanced = values("balanced_accuracy")
                safe = values("safe_recall")
                warning = values("warning_recall")
                failure = values("failure_recall")
                runtime = values("runtime")
                holdout_runtime = values("holdout_runtime")
                discovery = [
                    row["both_transitions_discovered"]
                    for row in cell
                    if row["both_transitions_discovered"] is not None
                ]
                warning_count = [
                    row["convergence_warnings"]
                    for row in cell
                    if isinstance(row["convergence_warnings"], (int, float))
                ]
                report_rows.append({
                    "benchmark": benchmark,
                    "budget": budget,
                    "strategy": strategy,
                    "valid_common_boundary_error": len(error),
                    "missing_common_boundary_error": len(cell) - len(error),
                    "common_boundary_error_mean": mean(error),
                    "common_boundary_error_median": median(error),
                    "common_boundary_error_sd": sd(error),
                    "both_transitions_discovery_rate": (
                        sum(bool(value) for value in discovery) / len(discovery)
                        if discovery else None
                    ),
                    "macro_f1_mean": mean(macro),
                    "balanced_accuracy_mean": mean(balanced),
                    "safe_recall_mean": mean(safe),
                    "warning_recall_mean": mean(warning),
                    "failure_recall_mean": mean(failure),
                    "runtime_mean_seconds": mean(runtime),
                    "holdout_runtime_mean_seconds": mean(holdout_runtime),
                    "convergence_warning_count": sum(warning_count),
                    "failed_attempts": sum(row["failed_attempts"] or 0 for row in cell),
                    "not_evaluable_attempts": sum(row["not_evaluable"] or 0 for row in cell),
                    "warmup_attempts": sum(
                        row["warmup_attempts"] or 0 for row in cell
                        if row["warmup_attempts"] is not None
                    ),
                    "adaptive_attempts": sum(
                        row["adaptive_attempts"] or 0 for row in cell
                        if row["adaptive_attempts"] is not None
                    ),
                })

    data = OUTPUT / "data"
    data.mkdir(parents=True, exist_ok=True)
    fieldnames = list(report_rows[0])
    with (data / "nine_strategy_complete_report.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(report_rows)
    (data / "nine_strategy_complete_report.json").write_text(
        json.dumps({"trial_count": len(rows), "rows": report_rows}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Report generated from {len(rows)} main-study trials")


if __name__ == "__main__":
    main()
