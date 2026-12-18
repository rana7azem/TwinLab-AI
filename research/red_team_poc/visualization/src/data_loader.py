"""Load and reconcile final-study aggregates and per-trial metric artifacts."""

from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .validation import (
    BENCHMARKS,
    BUDGETS,
    STRATEGIES,
    expected_artifact_paths,
    expected_trial_keys,
    trial_key,
    validate_manifest,
    validate_trial_inventory,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_STUDY_ROOT = REPOSITORY_ROOT / "research" / "red_team_poc" / "results" / "final_30_paired_seed_v1"


@dataclass
class StudyData:
    root: Path
    manifest: dict[str, Any]
    summary: dict[str, Any]
    trials: list[dict[str, Any]]
    metrics_by_key: dict[tuple[str, int, str, int], dict[str, Any]]
    workflows_by_key: dict[tuple[str, int, str, int], dict[str, Any]]


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read valid JSON from {path}") from exc
    if not isinstance(value, dict):
        raise TypeError(f"expected a JSON object in {path}")
    return value


def _optional_float(value: Any, field: str) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} is not a number or unavailable: {value!r}") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field} must be finite or null, got {value!r}")
    return number


def _load_trials(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {
            "benchmark", "budget", "strategy", "seed", "evaluation_attempts",
            "completed_executions", "common_boundary_error", "native_boundary_error",
            "macro_f1", "balanced_accuracy", "runtime_total_seconds",
        }
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(f"{path} lacks required final_trials.csv columns")
        rows = list(reader)
    for row in rows:
        for name in ("budget", "seed", "evaluation_attempts", "completed_executions"):
            try:
                row[name] = int(row[name])
            except (ValueError, TypeError) as exc:
                raise ValueError(f"invalid integer {name} in final_trials.csv row {row!r}") from exc
        for name in (
            "common_boundary_error", "native_boundary_error", "macro_f1",
            "balanced_accuracy", "log_loss", "multiclass_brier_score", "runtime_total_seconds",
        ):
            row[name] = _optional_float(row.get(name), name)
    return rows


def _near(left: float | None, right: float | None, *, field: str, key: tuple) -> None:
    if left is None or right is None:
        if left is not right:
            raise ValueError(f"{field} differs between CSV and metrics artifact for {key}")
    elif not math.isclose(left, right, rel_tol=1e-11, abs_tol=1e-12):
        raise ValueError(f"{field} differs between CSV and metrics artifact for {key}: {left} != {right}")


def _validate_artifact_identity(key: tuple[str, int, str, int], metrics: dict[str, Any], workflow: dict[str, Any]) -> None:
    if trial_key(metrics) != key:
        raise ValueError(f"metrics artifact identity mismatch at {key}")
    config = workflow.get("config", {})
    benchmark = {
        "synthetic-2d-v1": "linear",
        "synthetic-nonlinear-2d-v1": "nonlinear",
    }.get(config.get("benchmark_version"))
    workflow_key = (
        str(benchmark), int(config.get("budget", -1)),
        str(config.get("strategy")), int(config.get("seed", -1)),
    )
    if workflow_key != key:
        raise ValueError(f"workflow artifact identity mismatch at {key}")
    if metrics.get("provenance") != "SYNTHETIC" or workflow.get("provenance") != "SYNTHETIC":
        raise ValueError(f"non-synthetic provenance found for {key}")


def _key_from_filename(path: Path, root: Path) -> tuple[str, int, str, int]:
    try:
        parts = path.relative_to(root).parts
        benchmark = parts[0]
        budget_part = parts[1]
        if benchmark not in BENCHMARKS or not budget_part.startswith("budget_"):
            raise ValueError
        budget = int(budget_part.removeprefix("budget_"))
        stem = path.stem
        for strategy in STRATEGIES:
            prefix = f"{strategy}-seed"
            if stem.startswith(prefix):
                return benchmark, budget, strategy, int(stem[len(prefix):])
    except (IndexError, TypeError, ValueError) as exc:
        raise ValueError(f"unexpected trial artifact path: {path}") from exc
    raise ValueError(f"unexpected trial artifact filename: {path}")


def _validate_summary(summary: dict[str, Any], trials: list[dict[str, Any]]) -> None:
    metric_map = {
        "common_boundary_error": "common_boundary_error",
        "native_boundary_error": "native_boundary_error",
        "macro_f1": "macro_f1",
        "balanced_accuracy": "balanced_accuracy",
    }
    for benchmark in BENCHMARKS:
        for budget in BUDGETS:
            cell = [r for r in trials if r["benchmark"] == benchmark and r["budget"] == budget]
            for summary_metric, row_metric in metric_map.items():
                for strategy in STRATEGIES:
                    values = [r[row_metric] for r in cell if r["strategy"] == strategy and r[row_metric] is not None]
                    recorded = summary["metrics"][benchmark][str(budget)][summary_metric][strategy]
                    if int(recorded["n_valid"]) != len(values):
                        raise ValueError(f"summary n_valid mismatch for {benchmark}/{budget}/{strategy}/{summary_metric}")
                    if values:
                        mean = sum(values) / len(values)
                        if not math.isclose(mean, float(recorded["mean"]), rel_tol=1e-10, abs_tol=1e-12):
                            raise ValueError(f"summary mean mismatch for {benchmark}/{budget}/{strategy}/{summary_metric}")


def load_study(root: Path | str = DEFAULT_STUDY_ROOT) -> StudyData:
    """Validate the frozen 720-trial study without loading SVG contents."""
    root = Path(root).resolve()
    manifest = _read_json(root / "manifest.json")
    validate_manifest(manifest)
    summary = _read_json(root / "final_summary.json")
    trials = _load_trials(root / "final_trials.csv")
    expected = expected_trial_keys()
    keys = [trial_key(row) for row in trials]
    validate_trial_inventory(keys, expected)

    metric_paths = list(root.rglob("*-metrics.json"))
    metric_records = [_read_json(path) for path in metric_paths]
    metric_keys = [trial_key(record) for record in metric_records]
    validate_trial_inventory(metric_keys, expected)
    metrics_by_key = dict(zip(metric_keys, metric_records, strict=True))
    workflow_paths = list(root.rglob("*-workflow.json"))
    workflows = [_read_json(path) for path in workflow_paths]
    workflow_keys = []
    for workflow in workflows:
        config = workflow.get("config", {})
        benchmark = {
            "synthetic-2d-v1": "linear",
            "synthetic-nonlinear-2d-v1": "nonlinear",
        }.get(config.get("benchmark_version"))
        workflow_keys.append(
            (str(benchmark), int(config.get("budget", -1)), str(config.get("strategy")), int(config.get("seed", -1)))
        )
    validate_trial_inventory(workflow_keys, expected)
    workflows_by_key = dict(zip(workflow_keys, workflows, strict=True))
    for suffix in ("csv", "svg"):
        paths = list(root.rglob(f"*-seed*.{suffix}"))
        file_keys = [_key_from_filename(path, root) for path in paths]
        validate_trial_inventory(file_keys, expected)

    for row in trials:
        key = trial_key(row)
        paths = expected_artifact_paths(root, key)
        missing = [name for name, path in paths.items() if not path.is_file()]
        if missing:
            raise ValueError(f"missing associated artifacts for {key}: {', '.join(missing)}")
        metrics = metrics_by_key[key]
        workflow = workflows_by_key[key]
        _validate_artifact_identity(key, metrics, workflow)
        for csv_metric, stored_metric in (
            ("common_boundary_error", "common_boundary_error"),
            ("native_boundary_error", "native_boundary_error"),
            ("macro_f1", "macro_f1"),
            ("balanced_accuracy", "balanced_accuracy"),
        ):
            stored = metrics.get(stored_metric)
            if stored_metric in {"macro_f1", "balanced_accuracy"}:
                stored = metrics.get("holdout_metrics", {}).get(stored_metric)
            _near(row[csv_metric], _optional_float(stored, stored_metric), field=csv_metric, key=key)
        runtime = metrics.get("runtime_seconds", {}).get("total")
        _near(row["runtime_total_seconds"], _optional_float(runtime, "runtime_seconds.total"), field="runtime_total_seconds", key=key)
        if int(metrics.get("evaluation_attempts", -1)) != row["evaluation_attempts"]:
            raise ValueError(f"attempt count mismatch for {key}")
        if metrics.get("common_boundary_error") is None and not metrics.get("common_boundary_error_unavailable_reason"):
            raise ValueError(f"undefined common boundary error lacks an unavailable reason for {key}")
        if metrics.get("native_boundary_error") is None and not metrics.get("native_boundary_error_unavailable_reason"):
            raise ValueError(f"undefined native boundary error lacks an unavailable reason for {key}")
        workflows_by_key[key] = workflow

    _validate_summary(summary, trials)
    return StudyData(root, manifest, summary, trials, metrics_by_key, workflows_by_key)
