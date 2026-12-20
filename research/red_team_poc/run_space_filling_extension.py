"""Run the frozen Sobol/LHS synthetic extension without touching the original study."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import statistics
import sys
import time
from itertools import product
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RESEARCH_ROOT = ROOT / "research" / "red_team_poc"
RESULTS_ROOT = RESEARCH_ROOT / "results"
ORIGINAL_STUDY = RESULTS_ROOT / "final_30_paired_seed_v1"
EXTENSION_NAME = "space_filling_extension_v1"
SMOKE_NAME = "space_filling_smoke_v1"
STUDY_STATUS = "Internal synthetic development study — formal research protocol approval pending."
BENCHMARKS = ("linear", "nonlinear")
BUDGETS = (20, 40, 60)
SEEDS = tuple(range(202801, 202831))
STRATEGIES = ("sobol", "latin_hypercube")
SMOKE_SEEDS = (17, 23)
SMOKE_BUDGETS = (8,)
EXTENSION_PROTOCOL = RESEARCH_ROOT / "docs" / "SPACE_FILLING_EXTENSION_PROTOCOL.md"

if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))
if str(RESEARCH_ROOT) not in sys.path:
    sys.path.insert(0, str(RESEARCH_ROOT))

import numpy as np
from app.modules.agents.red_team.application.reporting import (
    write_csv,
    write_json,
    write_svg,
)

# Reuse the established trial/metric pipeline rather than duplicating it.
from run_adaptive_comparison import _source_manifest, _trial
from scipy.stats import qmc, t


def directory_fingerprint(root: Path) -> dict[str, Any]:
    """Fingerprint sorted paths, each file's SHA-256, and its byte size."""
    files = sorted(path for path in root.rglob("*") if path.is_file())
    digest = hashlib.sha256()
    total_bytes = 0
    for path in files:
        size = path.stat().st_size
        total_bytes += size
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        with path.open("rb") as stream:
            file_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        digest.update(file_hash.encode("ascii"))
        digest.update(b"\0")
        digest.update(str(size).encode("ascii"))
        digest.update(b"\n")
    return {"files": len(files), "bytes": total_bytes, "sha256": digest.hexdigest()}


def _source_provenance() -> dict[str, Any]:
    environment = _source_manifest()
    source_files = (
        Path(__file__).resolve(),
        ROOT / "backend/pyproject.toml",
        ROOT / "backend/app/modules/agents/red_team/algorithms/sampling.py",
        ROOT / "backend/app/modules/agents/red_team/algorithms/strategy.py",
        ROOT / "backend/app/modules/agents/red_team/application/service.py",
        ROOT / "backend/app/modules/agents/red_team/domain/__init__.py",
        ROOT / "research/red_team_poc/run_adaptive_comparison.py",
        ROOT / "research/red_team_poc/holdout.py",
        EXTENSION_PROTOCOL,
    )
    environment["space_filling_source_sha256"] = {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in source_files
    }
    environment["scipy_qmc_api"] = "rng=numpy.random.default_rng(seed)"
    return environment


def _space_filling_metrics(result) -> dict[str, Any]:
    space = result.config.space
    points = np.asarray(
        [
            [
                (record.candidate.x1 - space.x1_bounds[0])
                / (space.x1_bounds[1] - space.x1_bounds[0]),
                (record.candidate.x2 - space.x2_bounds[0])
                / (space.x2_bounds[1] - space.x2_bounds[0]),
            ]
            for record in result.candidates
            if record.budget_consumed
        ],
        dtype=float,
    )
    if len(points) < 2:
        minimum_distance = None
    else:
        differences = points[:, None, :] - points[None, :, :]
        distances = np.sqrt(np.sum(differences * differences, axis=2))
        distances[np.diag_indices_from(distances)] = np.inf
        minimum_distance = float(np.min(distances))
    cells = {
        (min(4, int(x * 5)), min(4, int(y * 5)))
        for x, y in points
    }
    return {
        "minimum_pairwise_distance_normalized": minimum_distance,
        "centered_discrepancy": float(qmc.discrepancy(points)) if len(points) else None,
        "occupied_cells_5x5": len(cells),
        "coverage_fraction_5x5": len(cells) / 25,
        "candidate_count": len(points),
        "interpretation": "Supplementary exploratory diagnostics; not primary study outcomes.",
    }


def _summarize_values(values: list[float | None]) -> dict[str, Any]:
    valid = [value for value in values if value is not None and math.isfinite(value)]
    return {
        "n_valid": len(valid),
        "n_missing": len(values) - len(valid),
        "mean": statistics.mean(valid) if valid else None,
        "median": statistics.median(valid) if valid else None,
        "sample_sd": statistics.stdev(valid) if len(valid) > 1 else None,
        "min": min(valid) if valid else None,
        "max": max(valid) if valid else None,
    }


def _paired_contrast(values: list[tuple[float, float]]) -> dict[str, Any]:
    differences = [candidate - baseline for candidate, baseline in values]
    summary = _summarize_values(differences)
    if len(differences) > 1:
        mean = statistics.mean(differences)
        standard_error = statistics.stdev(differences) / math.sqrt(len(differences))
        margin = float(t.ppf(0.975, len(differences) - 1)) * standard_error
        interval = [mean - margin, mean + margin]
    else:
        interval = None
    return {**summary, "exploratory_unadjusted_95pct_t_interval": interval}


def _summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "provenance": "SYNTHETIC",
        "study_status": STUDY_STATUS,
        "classification_note": "Internal development only; OD-01, OD-09, OD-10 remain open.",
        "completed_trials": len(records),
        "metrics": {},
        "space_filling_diagnostics": {},
        "paired_contrasts_vs": {},
        "statistical_note": "Exploratory, unadjusted intervals; no confirmatory superiority claims.",
    }
    metric_getters = {
        "common_boundary_error": lambda row: row.get("common_boundary_error"),
        "native_boundary_error": lambda row: row.get("native_boundary_error"),
        "both_transitions_discovered": lambda row: (
            float(row["common_transition_discovery"]["both_transitions_discovered"])
            if row.get("common_transition_discovery", {}).get("both_transitions_discovered") is not None
            else None
        ),
        "macro_f1": lambda row: row.get("holdout_metrics", {}).get("macro_f1"),
        "balanced_accuracy": lambda row: row.get("holdout_metrics", {}).get("balanced_accuracy"),
        "log_loss": lambda row: row.get("holdout_metrics", {}).get("log_loss"),
        "multiclass_brier_score": lambda row: row.get("holdout_metrics", {}).get("multiclass_brier_score"),
        "runtime_total_seconds": lambda row: row.get("runtime_seconds", {}).get("total"),
        "search_runtime_seconds": lambda row: row.get("runtime_seconds", {}).get("workflow_including_adaptive_fits"),
        "holdout_scoring_runtime_seconds": lambda row: row.get("runtime_seconds", {}).get("final_holdout_scoring"),
    }
    for benchmark, budget in product(BENCHMARKS, BUDGETS):
        cell_key = f"{benchmark}/budget_{budget}"
        rows = [r for r in records if r["benchmark"] == benchmark and r["budget"] == budget]
        summary["metrics"][cell_key] = {
            metric: {
                strategy: _summarize_values(
                    [getter(r) for r in rows if r["strategy"] == strategy]
                )
                for strategy in STRATEGIES
            }
            for metric, getter in metric_getters.items()
        }
        summary["space_filling_diagnostics"][cell_key] = {
            strategy: {
                diagnostic: _summarize_values(
                    [r.get("space_filling_metrics", {}).get(diagnostic) for r in rows if r["strategy"] == strategy]
                )
                for diagnostic in (
                    "minimum_pairwise_distance_normalized",
                    "centered_discrepancy",
                    "coverage_fraction_5x5",
                )
            }
            for strategy in STRATEGIES
        }
        summary["paired_contrasts_vs"][cell_key] = {}
        for metric, getter in metric_getters.items():
            summary["paired_contrasts_vs"][cell_key][metric] = {}
            for strategy, baseline in product(STRATEGIES, STRATEGIES):
                if strategy == baseline:
                    continue
                pairs = []
                for seed in SEEDS:
                    candidate = next((r for r in rows if r["strategy"] == strategy and r["seed"] == seed), None)
                    reference = next((r for r in rows if r["strategy"] == baseline and r["seed"] == seed), None)
                    if candidate is None or reference is None:
                        continue
                    left, right = getter(candidate), getter(reference)
                    if left is not None and right is not None:
                        pairs.append((float(left), float(right)))
                summary["paired_contrasts_vs"][cell_key][metric][f"{strategy}_minus_{baseline}"] = _paired_contrast(pairs)
    return summary


def _write_trials_csv(records: list[dict[str, Any]], path: Path) -> None:
    columns = (
        "benchmark", "budget", "strategy", "seed", "evaluation_attempts",
        "completed_executions", "failed_executions", "eligible_training_observations",
        "not_evaluable_observations", "warmup_attempts", "adaptive_attempts",
        "common_boundary_error", "native_boundary_error", "macro_f1", "balanced_accuracy",
        "log_loss", "multiclass_brier_score", "runtime_total_seconds",
        "search_runtime_seconds", "boundary_scoring_runtime_seconds",
        "holdout_scoring_runtime_seconds", "workflow_convergence_warning_count",
        "scoring_convergence_warning_count",
    )
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for record in records:
            holdout = record.get("holdout_metrics", {})
            runtime = record.get("runtime_seconds", {})
            writer.writerow(
                {
                    **{name: record.get(name) for name in columns},
                    "macro_f1": holdout.get("macro_f1"),
                    "balanced_accuracy": holdout.get("balanced_accuracy"),
                    "log_loss": holdout.get("log_loss"),
                    "multiclass_brier_score": holdout.get("multiclass_brier_score"),
                    "runtime_total_seconds": runtime.get("total"),
                    "search_runtime_seconds": runtime.get("workflow_including_adaptive_fits"),
                    "boundary_scoring_runtime_seconds": runtime.get("common_and_native_boundary_scoring"),
                    "holdout_scoring_runtime_seconds": runtime.get("final_holdout_scoring"),
                }
            )


def _run(output_final: Path, *, smoke: bool, pool_resolution: int, holdout_resolution: int) -> None:
    output_final = output_final.resolve()
    results_root = RESULTS_ROOT.resolve()
    if results_root not in output_final.parents:
        raise ValueError(f"output must be a new directory under {results_root}")
    if output_final == ORIGINAL_STUDY.resolve() or ORIGINAL_STUDY.resolve() in output_final.parents:
        raise ValueError("extension output cannot be inside the immutable original study")
    if not EXTENSION_PROTOCOL.is_file():
        raise FileNotFoundError(f"frozen protocol is missing: {EXTENSION_PROTOCOL}")
    staging = output_final.with_name(f".{output_final.name}.inprogress")
    if output_final.exists() or staging.exists():
        raise FileExistsError(f"refusing to overwrite existing output or staging directory: {output_final} / {staging}")

    seeds = SMOKE_SEEDS if smoke else SEEDS
    budgets = SMOKE_BUDGETS if smoke else BUDGETS
    benchmark_names = BENCHMARKS
    planned = len(seeds) * len(budgets) * len(benchmark_names) * len(STRATEGIES)
    original_before = directory_fingerprint(ORIGINAL_STUDY.resolve())
    staging.mkdir(parents=True, exist_ok=False)
    manifest = {
        "study": output_final.name,
        "study_status": STUDY_STATUS,
        "status": "RUNNING",
        "planned_trials": planned,
        "completed_trials": 0,
        "planned_evaluation_attempts": sum(budgets) * len(seeds) * len(benchmark_names) * len(STRATEGIES),
        "completed_evaluation_attempts": 0,
        "completed_cells": [],
        "seeds": list(seeds),
        "benchmarks": list(benchmark_names),
        "budgets": list(budgets),
        "strategies": list(STRATEGIES),
        "strategy_versions": {
            "sobol": "sobol-scrambled-prefix-v1",
            "latin_hypercube": "latin-hypercube-scrambled-qmc-v1",
        },
        "candidate_pool_resolution": pool_resolution,
        "holdout_resolution": holdout_resolution,
        "sampling_policy": {
            "sobol": "smallest power-of-two scrambled design; evaluate requested prefix only",
            "latin_hypercube": "one standard scrambled LHS design of exactly the requested budget; no optimization",
        },
        "source_environment": _source_provenance(),
        "protocol_path": str(EXTENSION_PROTOCOL.relative_to(ROOT)),
        "original_study_fingerprint_before_extension": original_before,
        "execution_started_unix": time.time(),
        "smoke_run": smoke,
    }
    (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    records: list[dict[str, Any]] = []
    try:
        for benchmark, budget in product(benchmark_names, budgets):
            cell_dir = staging / benchmark / f"budget_{budget}"
            cell_dir.mkdir(parents=True, exist_ok=False)
            cell_records = []
            for strategy in STRATEGIES:
                for seed in seeds:
                    record, result = _trial(
                        benchmark,
                        strategy,
                        seed,
                        budget,
                        pool_resolution,
                        holdout_resolution,
                    )
                    record["space_filling_metrics"] = _space_filling_metrics(result)
                    record["sampling_configuration"] = (
                        dict(result.candidates[0].strategy_metadata) if result.candidates else {}
                    )
                    record["sampling_configuration"].pop("candidate_sequence_index", None)
                    records.append(record)
                    cell_records.append(record)
                    stem = f"{strategy}-seed{seed}"
                    write_json(result, cell_dir / f"{stem}-workflow.json")
                    write_csv(result, cell_dir / f"{stem}.csv")
                    write_svg(result, cell_dir / f"{stem}.svg")
                    (cell_dir / f"{stem}-metrics.json").write_text(
                        json.dumps(record, indent=2), encoding="utf-8"
                    )
                    manifest["completed_trials"] = len(records)
                    manifest["completed_evaluation_attempts"] += record["evaluation_attempts"]
                    (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
                    print(f"[{len(records)}/{planned}] {benchmark} budget={budget} {strategy} seed={seed}", flush=True)
            (cell_dir / "summary.json").write_text(
                json.dumps({"provenance": "SYNTHETIC", "results": cell_records}, indent=2),
                encoding="utf-8",
            )
            manifest["completed_cells"].append(f"{benchmark}/budget_{budget}")
            (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        expected_keys = {
            (benchmark, budget, strategy, seed)
            for benchmark, budget, strategy, seed in product(benchmark_names, budgets, STRATEGIES, seeds)
        }
        actual_keys = {
            (record["benchmark"], record["budget"], record["strategy"], record["seed"])
            for record in records
        }
        if len(records) != planned or actual_keys != expected_keys:
            raise ValueError("extension trial inventory is incomplete, duplicated, or unexpected")
        expected_attempts = sum(budgets) * len(seeds) * len(benchmark_names) * len(STRATEGIES)
        if manifest["completed_evaluation_attempts"] != expected_attempts:
            raise ValueError("extension attempt count does not match the frozen design")
        (staging / "final_summary.json").write_text(json.dumps(_summary(records), indent=2), encoding="utf-8")
        _write_trials_csv(records, staging / "final_trials.csv")
        final_fingerprint = directory_fingerprint(ORIGINAL_STUDY.resolve())
        if final_fingerprint != original_before:
            raise RuntimeError("original study fingerprint changed during extension execution")
        manifest["original_study_fingerprint_after_extension"] = final_fingerprint
        manifest["status"] = "COMPLETE"
        manifest["execution_finished_unix"] = time.time()
        manifest["runtime_seconds"] = manifest["execution_finished_unix"] - manifest["execution_started_unix"]
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        os.rename(staging, output_final)
    except BaseException as exc:
        manifest["status"] = "INCOMPLETE"
        manifest["failure"] = f"{type(exc).__name__}: {exc}"
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        raise
    print(
        json.dumps(
            {
                "output": str(output_final),
                "status": "COMPLETE",
                "trials": manifest["completed_trials"],
                "evaluation_attempts": manifest["completed_evaluation_attempts"],
                "runtime_seconds": manifest["runtime_seconds"],
            },
            indent=2,
        ),
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="run separate development seeds 17 and 23 at budget 8")
    parser.add_argument("--pool-resolution", type=int, default=20)
    parser.add_argument("--holdout-resolution", type=int, default=31)
    args = parser.parse_args()
    if args.pool_resolution < 2 or args.holdout_resolution < 2:
        parser.error("pool and holdout resolutions must be at least 2")
    name = SMOKE_NAME if args.smoke else EXTENSION_NAME
    try:
        _run(
            RESULTS_ROOT / name,
            smoke=args.smoke,
            pool_resolution=args.pool_resolution,
            holdout_resolution=args.holdout_resolution,
        )
    except (FileExistsError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
