# ruff: noqa: E402

from __future__ import annotations

# This research script adds the backend source directory before importing the package below.
import argparse
import csv
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import time
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import numpy
import scipy
import sklearn
from holdout import boundary_comparison, build_reference_holdout, classification_metrics
from sklearn.exceptions import ConvergenceWarning

from app.modules.agents.red_team.algorithms.gpc import GPC_STRATEGY_VERSION
from app.modules.agents.red_team.algorithms.gpc_model import (
    GaussianProcessClassifierModel,
    InsufficientTrainingClasses,
)
from app.modules.agents.red_team.algorithms.sampling import grid_candidates
from app.modules.agents.red_team.application.reporting import (
    write_csv,
    write_json,
    write_svg,
)
from app.modules.agents.red_team.application.service import RedTeamWorkflow
from app.modules.agents.red_team.domain import (
    Classification,
    ParameterSpace,
    SessionConfig,
)
from app.modules.agents.red_team.infrastructure.execution import (
    SyntheticExecutionAdapter,
)
from app.modules.agents.red_team.infrastructure.synthetic.oracle import (
    SyntheticNonlinearOracle,
    SyntheticOracle,
)

FINAL_SEEDS = tuple(range(202801, 202831))
FINAL_STUDY = "final_30_paired_seed_v1"
FINAL_BENCHMARKS = ("linear", "nonlinear")
FINAL_BUDGETS = (20, 40, 60)
SOURCE_FILES = (
    Path(__file__).resolve(),
    ROOT / "backend/pyproject.toml",
    ROOT / "backend/app/modules/agents/red_team/algorithms/gpc.py",
    ROOT / "backend/app/modules/agents/red_team/algorithms/gpc_model.py",
    ROOT / "backend/app/modules/agents/red_team/algorithms/acquisition.py",
    ROOT / "backend/app/modules/agents/red_team/algorithms/sampling.py",
    ROOT / "backend/app/modules/agents/red_team/application/estimation.py",
    ROOT / "backend/app/modules/agents/red_team/application/service.py",
    ROOT / "research/red_team_poc/holdout.py",
)

STRATEGIES = ("random", "grid", "gpc_uncertainty", "gpc_boundary")
PAIRED_SEEDS = (17, 23, 41, 53, 67)
EXTENDED_SEEDS = PAIRED_SEEDS + tuple(1009 + 11 * index for index in range(25))
CLASS_ORDER = (Classification.SAFE, Classification.WARNING, Classification.FAILURE)


def _initial_training_budget(result, strategy: str) -> int | None:
    if not strategy.startswith("gpc_"):
        return 0
    counts = {label: 0 for label in CLASS_ORDER}
    by_sequence = {record.sequence: record for record in result.candidates}
    for observation in sorted(result.observations, key=lambda item: item.candidate_sequence):
        if observation.classification not in counts:
            continue
        counts[observation.classification] += 1
        if sum(counts.values()) >= 12 and min(counts.values()) >= 2:
            return sum(
                1
                for sequence in range(1, observation.candidate_sequence + 1)
                if by_sequence[sequence].budget_consumed
            )
    return None


def _phase_attempt_counts(result, strategy: str) -> tuple[int, int]:
    attempts = [record for record in result.candidates if record.budget_consumed]
    if not strategy.startswith("gpc_"):
        return 0, 0
    adaptive_sequences = [
        record.sequence
        for record in result.candidates
        if record.strategy_metadata.get("cold_start") is False
    ]
    if not adaptive_sequences:
        return len(attempts), 0
    first_adaptive_sequence = min(adaptive_sequences)
    return (
        sum(record.sequence < first_adaptive_sequence for record in attempts),
        sum(record.sequence >= first_adaptive_sequence for record in attempts),
    )


def _trial(
    benchmark: str,
    strategy: str,
    seed: int,
    budget: int,
    pool_resolution: int,
    holdout_resolution: int,
) -> tuple[dict, object]:
    space = ParameterSpace()
    benchmark_version = "synthetic-2d-v1" if benchmark == "linear" else "synthetic-nonlinear-2d-v1"
    oracle_type = SyntheticOracle if benchmark == "linear" else SyntheticNonlinearOracle
    evaluator_version = (
        "synthetic-regions-v1" if benchmark == "linear" else "synthetic-concentric-regions-v1"
    )
    candidate_pool = tuple(
        grid_candidates(space, pool_resolution**2, (pool_resolution, pool_resolution))
    )
    config = SessionConfig(
        strategy,
        budget,
        seed,
        strategy_version=GPC_STRATEGY_VERSION if strategy.startswith("gpc_") else None,
        space=space,
        benchmark_version=benchmark_version,
        evaluator_version=evaluator_version,
    )
    start = time.perf_counter()
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", ConvergenceWarning)
        result = RedTeamWorkflow(
            config,
            SyntheticExecutionAdapter(oracle_type(seed=seed)),
            candidate_pool=candidate_pool,
        ).run()
    workflow_runtime = time.perf_counter() - start
    workflow_convergence_warnings = sum(
        issubclass(item.category, ConvergenceWarning) for item in captured
    )

    boundary_start = time.perf_counter()
    boundary_scores = boundary_comparison(
        result.observations,
        result.boundary_estimate,
        benchmark_version,
    )
    boundary_scoring_runtime = time.perf_counter() - boundary_start

    holdout = build_reference_holdout(
        benchmark_version, space, (holdout_resolution, holdout_resolution)
    )
    scoring_start = time.perf_counter()
    classifier = GaussianProcessClassifierModel(space, random_state=seed)
    with warnings.catch_warnings(record=True) as scoring_captured:
        warnings.simplefilter("always", ConvergenceWarning)
        try:
            classifier.fit(result.observations)
            metrics = classification_metrics(holdout, classifier.predict_proba(holdout.points))
        except InsufficientTrainingClasses as exc:
            metrics = {"unavailable_reason": str(exc)}
    scoring_convergence_warnings = sum(
        issubclass(item.category, ConvergenceWarning) for item in scoring_captured
    )
    scoring_runtime = time.perf_counter() - scoring_start

    adaptive_records = [
        record
        for record in result.candidates
        if record.strategy_metadata.get("cold_start") is False
    ]
    acquisition_records = [
        {
            "candidate_sequence": record.sequence,
            "score": record.selection_score,
            "rationale": record.selection_rationale,
            "model_version": record.strategy_metadata.get("model_version"),
            "training_observation_sequences": record.strategy_metadata.get(
                "training_observation_sequences", []
            ),
            "class_counts": record.strategy_metadata.get("class_counts"),
            "prediction_reliability": record.strategy_metadata.get("prediction_reliability"),
        }
        for record in adaptive_records
    ]
    eligible_observations = [
        observation
        for observation in result.observations
        if observation.classification in CLASS_ORDER
    ]
    training_class_counts = {
        label.value: sum(
            observation.classification == label for observation in eligible_observations
        )
        for label in CLASS_ORDER
    }
    completed_executions = sum(
        record.budget_consumed and record.execution_status == "COMPLETED"
        for record in result.candidates
    )
    failed_executions = sum(
        record.budget_consumed and record.execution_status != "COMPLETED"
        for record in result.candidates
    )
    not_evaluable_observations = sum(
        observation.classification == Classification.NOT_EVALUABLE
        for observation in result.observations
    )
    warmup_attempts, adaptive_attempts = _phase_attempt_counts(result, strategy)
    model_metadata = {
        "library": "scikit-learn",
        "library_version": sklearn.__version__,
        "model_version": classifier.version,
        "classifier": "GaussianProcessClassifier",
        "multi_class": "one_vs_rest",
        "kernel": "ConstantKernel(1.0,(1e-3,1e3))*RBF([0.25,0.25],(0.03,2.0))",
        "optimizer": "fmin_l_bfgs_b",
        "n_restarts_optimizer": 0,
        "max_iter_predict": 100,
        "n_jobs": 1,
        "class_order": [label.value for label in CLASS_ORDER],
        "random_state": seed,
        "feature_normalization": "min-max from configured parameter bounds",
        "training_observation_sequences": [
            observation.candidate_sequence for observation in eligible_observations
        ],
        "training_class_counts": training_class_counts,
        "prediction_reliability": classifier.prediction_reliability,
    }
    record = {
        "provenance": "SYNTHETIC",
        "benchmark": benchmark,
        "benchmark_version": benchmark_version,
        "strategy": strategy,
        "strategy_version": result.config.strategy_version,
        "seed": seed,
        "parameter_space": {
            "x1_bounds": space.x1_bounds,
            "x2_bounds": space.x2_bounds,
            "version": space.version,
        },
        "budget": budget,
        "initial_training_budget": _initial_training_budget(result, strategy),
        "evaluation_attempts": result.budget_consumed,
        "completed_executions": completed_executions,
        "failed_executions": failed_executions,
        "not_evaluable_observations": not_evaluable_observations,
        "eligible_training_observations": len(eligible_observations),
        "warmup_attempts": warmup_attempts,
        "adaptive_attempts": adaptive_attempts,
        "warmup_configuration": (
            {
                "policy": "stratified_latin_hypercube_then_maximin",
                "minimum_training_observations": 12,
                "minimum_observations_per_class": 2,
            }
            if strategy.startswith("gpc_")
            else None
        ),
        "budget_consumed": result.budget_consumed,
        "observation_count": len(result.observations),
        "termination_reason": result.termination_reason,
        # Preserve the historical field's native-workflow meaning; primary metrics are separate.
        "boundary_diagnostic_error": boundary_scores["native_boundary_error"],
        **boundary_scores,
        "common_boundary_error_unavailable_reason": (
            None
            if boundary_scores["common_boundary_error"] is not None
            else "one or both common estimated transitions are missing"
        ),
        "native_boundary_error_unavailable_reason": (
            None
            if boundary_scores["native_boundary_error"] is not None
            else "one or both native estimated transitions are missing"
        ),
        "holdout_metrics": metrics,
        "holdout_provenance": "SYNTHETIC_REFERENCE_HOLDOUT",
        "model_configuration": model_metadata,
        "acquisition_configuration": (
            "predictive_entropy"
            if strategy == "gpc_uncertainty"
            else "adjacent_class_probability_mass"
            if strategy == "gpc_boundary"
            else None
        ),
        "acquisition_records": acquisition_records,
        "runtime_seconds": {
            "workflow_including_adaptive_fits": workflow_runtime,
            "common_and_native_boundary_scoring": boundary_scoring_runtime,
            "final_holdout_scoring": scoring_runtime,
            "total": workflow_runtime + boundary_scoring_runtime + scoring_runtime,
        },
        "convergence_warning_count": (workflow_convergence_warnings + scoring_convergence_warnings),
        "workflow_convergence_warning_count": workflow_convergence_warnings,
        "scoring_convergence_warning_count": scoring_convergence_warnings,
        "reproducibility_note": "Fixed benchmark, candidate pool, strategy configuration and seed.",
    }
    return record, result


def _source_manifest() -> dict:
    try:
        revision = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
        )
    except (OSError, subprocess.CalledProcessError):
        revision, dirty = None, None
    return {
        "git_revision": revision,
        "git_worktree_dirty": dirty,
        "source_sha256": {
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in SOURCE_FILES
        },
        "python": platform.python_version(),
        "platform": platform.platform(),
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
    }


def _metric_value(record: dict, metric: str):
    if metric == "common_boundary_error":
        return record.get(metric)
    if metric == "native_boundary_error":
        return record.get(metric)
    if metric == "both_transitions_discovered":
        return float(record["common_transition_discovery"]["both_transitions_discovered"])
    return record.get("holdout_metrics", {}).get(metric)


def _summarize_final(records: list[dict]) -> dict:
    metrics = (
        "common_boundary_error",
        "both_transitions_discovered",
        "native_boundary_error",
        "macro_f1",
        "balanced_accuracy",
        "log_loss",
        "multiclass_brier_score",
    )
    summary = {"metrics": {}, "paired_contrasts": {}, "grid_unique_trajectory_count": 1}
    for benchmark in FINAL_BENCHMARKS:
        summary["metrics"][benchmark] = {}
        summary["paired_contrasts"][benchmark] = {}
        for budget in FINAL_BUDGETS:
            cell = [r for r in records if r["benchmark"] == benchmark and r["budget"] == budget]
            summary["metrics"][benchmark][str(budget)] = {}
            summary["paired_contrasts"][benchmark][str(budget)] = {}
            for metric in metrics:
                summary["metrics"][benchmark][str(budget)][metric] = {}
                by_strategy = {
                    strategy: {
                        r["seed"]: _metric_value(r, metric)
                        for r in cell
                        if r["strategy"] == strategy
                    }
                    for strategy in STRATEGIES
                }
                for strategy, values_by_seed in by_strategy.items():
                    values = [
                        v
                        for v in values_by_seed.values()
                        if isinstance(v, (int, float)) and not isinstance(v, bool)
                    ]
                    entry = {"n_valid": len(values)}
                    if values:
                        entry.update(
                            {
                                "mean": statistics.mean(values),
                                "sample_sd": statistics.stdev(values) if len(values) > 1 else None,
                                "median": statistics.median(values),
                                "iqr": (
                                    statistics.quantiles(values, n=4)[2]
                                    - statistics.quantiles(values, n=4)[0]
                                )
                                if len(values) > 1
                                else 0.0,
                            }
                        )
                    summary["metrics"][benchmark][str(budget)][metric][strategy] = entry
                summary["paired_contrasts"][benchmark][str(budget)][metric] = {}
                for strategy in STRATEGIES:
                    if strategy in {"random", "grid"}:
                        continue
                    summary["paired_contrasts"][benchmark][str(budget)][metric][strategy] = {}
                    for baseline in ("random", "grid"):
                        pairs = [
                            by_strategy[strategy][seed] - by_strategy[baseline][seed]
                            for seed in FINAL_SEEDS
                            if isinstance(by_strategy[strategy].get(seed), (int, float))
                            and isinstance(by_strategy[baseline].get(seed), (int, float))
                        ]
                        contrast = {
                            "baseline": baseline,
                            "n_valid_pairs": len(pairs),
                            "mean_difference": statistics.mean(pairs) if pairs else None,
                        }
                        if len(pairs) > 1:
                            from scipy.stats import t

                            mean = statistics.mean(pairs)
                            se = statistics.stdev(pairs) / len(pairs) ** 0.5
                            margin = float(t.ppf(0.975, len(pairs) - 1)) * se
                            contrast["exploratory_95pct_t_interval"] = [
                                mean - margin,
                                mean + margin,
                            ]
                        else:
                            contrast["exploratory_95pct_t_interval"] = None
                        summary["paired_contrasts"][benchmark][str(budget)][metric][strategy][
                            baseline
                        ] = contrast
    return summary


def _write_final_study(output_root: Path, pool_resolution: int, holdout_resolution: int) -> None:
    expected = (ROOT / "research/red_team_poc/results" / FINAL_STUDY).resolve()
    output_root = output_root.resolve()
    staging = expected.with_name(f".{FINAL_STUDY}.inprogress")
    if output_root != expected:
        raise ValueError(f"final study output root must be exactly {expected}")
    if expected.exists() or staging.exists():
        raise FileExistsError(
            f"refusing to overwrite existing final or staging output: {expected} / {staging}"
        )
    staging.mkdir(parents=True, exist_ok=False)
    manifest = {
        "study": FINAL_STUDY,
        "study_status": (
            "Internal synthetic development study — formal research protocol approval pending."
        ),
        "status": "RUNNING",
        "planned_trials": 720,
        "completed_trials": 0,
        "completed_cells": [],
        "seeds": list(FINAL_SEEDS),
        "benchmarks": list(FINAL_BENCHMARKS),
        "budgets": list(FINAL_BUDGETS),
        "strategies": list(STRATEGIES),
        "candidate_pool_resolution": pool_resolution,
        "holdout_resolution": holdout_resolution,
        "source_environment": _source_manifest(),
    }
    (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    records = []
    try:
        for benchmark in FINAL_BENCHMARKS:
            for budget in FINAL_BUDGETS:
                cell_name = f"{benchmark}/budget_{budget}"
                cell_dir = staging / cell_name
                cell_dir.mkdir(parents=True, exist_ok=False)
                cell_records = []
                for strategy in STRATEGIES:
                    for seed in FINAL_SEEDS:
                        record, result = _trial(
                            benchmark, strategy, seed, budget, pool_resolution, holdout_resolution
                        )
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
                        (staging / "manifest.json").write_text(
                            json.dumps(manifest, indent=2), encoding="utf-8"
                        )
                (cell_dir / "summary.json").write_text(
                    json.dumps({"results": cell_records}, indent=2), encoding="utf-8"
                )
                manifest["completed_cells"].append(cell_name)
                (staging / "manifest.json").write_text(
                    json.dumps(manifest, indent=2), encoding="utf-8"
                )
        (staging / "final_summary.json").write_text(
            json.dumps(_summarize_final(records), indent=2), encoding="utf-8"
        )
        columns = (
            "benchmark",
            "budget",
            "strategy",
            "seed",
            "evaluation_attempts",
            "completed_executions",
            "failed_executions",
            "eligible_training_observations",
            "not_evaluable_observations",
            "warmup_attempts",
            "adaptive_attempts",
            "common_boundary_error",
            "native_boundary_error",
            "macro_f1",
            "balanced_accuracy",
            "log_loss",
            "multiclass_brier_score",
            "runtime_total_seconds",
        )
        with (staging / "final_trials.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            for r in records:
                row = {key: r.get(key) for key in columns}
                row["runtime_total_seconds"] = r["runtime_seconds"]["total"]
                row.update(
                    {
                        key: r["holdout_metrics"].get(key)
                        for key in (
                            "macro_f1",
                            "balanced_accuracy",
                            "log_loss",
                            "multiclass_brier_score",
                        )
                    }
                )
                writer.writerow(row)
        manifest["status"] = "COMPLETE"
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        os.rename(staging, expected)
    except BaseException as exc:
        manifest["status"] = "INCOMPLETE"
        manifest["failure"] = f"{type(exc).__name__}: {exc}"
        try:
            (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        except OSError:
            pass
        raise


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Paired synthetic Red-Team strategy comparison; no vehicle safety evidence."
    )
    parser.add_argument("--benchmark", choices=("linear", "nonlinear", "both"), required=True)
    parser.add_argument(
        "--study",
        choices=(
            "pilot",
            "30_paired_seed",
            "pilot_corrected",
            "30_paired_seed_corrected",
            "reliability_v2_budget20",
            "reliability_v2_budget40",
            "reliability_v2_budget60",
            "reliability_v3_budget20",
            "reliability_v3_budget40",
            "reliability_v3_budget60",
            "reliability_v4_budget20",
            "reliability_v4_budget40",
            "reliability_v4_budget60",
            FINAL_STUDY,
        ),
        default="pilot_corrected",
    )
    parser.add_argument("--budget", type=int, default=20)
    parser.add_argument(
        "--seeds",
        help=(
            "Comma-separated seed list; final study requires the predeclared "
            "202801-202830 sequence"
        ),
    )
    parser.add_argument("--candidate-pool-resolution", type=int, default=20)
    parser.add_argument("--holdout-resolution", type=int, default=31)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("research/red_team_poc/results/adaptive_comparison"),
    )
    args = parser.parse_args()
    if args.budget < 1 or args.candidate_pool_resolution < 2 or args.holdout_resolution < 2:
        parser.error("budget must be positive; candidate-pool and holdout resolutions must be >= 2")
    if args.study == FINAL_STUDY:
        try:
            parsed_seeds = (
                tuple(int(part.strip()) for part in args.seeds.split(",")) if args.seeds else ()
            )
        except ValueError:
            parser.error("--seeds must be a comma-separated list of integers")
        if args.benchmark != "both" or parsed_seeds != FINAL_SEEDS:
            parser.error(
                "final study requires --benchmark both and the exact predeclared "
                "seeds 202801-202830"
            )
        if args.budget != 20:
            parser.error("final study budgets are fixed at 20, 40 and 60")
        try:
            _write_final_study(
                args.output_root, args.candidate_pool_resolution, args.holdout_resolution
            )
        except (FileExistsError, ValueError) as exc:
            parser.error(str(exc))
        print(
            json.dumps(
                {"output": str(args.output_root), "status": "COMPLETE", "trials": 720}, indent=2
            )
        )
        return
    if args.benchmark == "both" or args.seeds:
        parser.error("--benchmark both and --seeds are reserved for the final study mode")
    is_pilot = args.study.startswith(
        ("pilot", "reliability_v2", "reliability_v3", "reliability_v4")
    )
    seeds = PAIRED_SEEDS if is_pilot else EXTENDED_SEEDS
    output = args.output_root / args.benchmark / args.study
    output.mkdir(parents=True, exist_ok=True)
    records = []
    for strategy in STRATEGIES:
        for seed in seeds:
            record, result = _trial(
                args.benchmark,
                strategy,
                seed,
                args.budget,
                args.candidate_pool_resolution,
                args.holdout_resolution,
            )
            records.append(record)
            stem = f"{strategy}-seed{seed}"
            write_json(result, output / f"{stem}-workflow.json")
            write_csv(result, output / f"{stem}.csv")
            write_svg(result, output / f"{stem}.svg")
            (output / f"{stem}-metrics.json").write_text(
                json.dumps(record, indent=2), encoding="utf-8"
            )
    (output / "summary.json").write_text(
        json.dumps(
            {
                "provenance": "SYNTHETIC",
                "benchmark": args.benchmark,
                "study": args.study,
                "paired_seeds": list(seeds),
                "strategies": list(STRATEGIES),
                "equal_evaluation_budget": args.budget,
                "candidate_pool_resolution": args.candidate_pool_resolution,
                "holdout_resolution": args.holdout_resolution,
                "results": records,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    columns = (
        "benchmark",
        "strategy",
        "seed",
        "budget",
        "initial_training_budget",
        "budget_consumed",
        "termination_reason",
        "boundary_diagnostic_error",
        "macro_f1",
        "balanced_accuracy",
        "log_loss",
        "multiclass_brier_score",
        "runtime_seconds_total",
    )
    with (output / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for record in records:
            metrics = record["holdout_metrics"]
            writer.writerow(
                {
                    "benchmark": record["benchmark_version"],
                    "strategy": record["strategy"],
                    "seed": record["seed"],
                    "budget": record["budget"],
                    "initial_training_budget": record["initial_training_budget"],
                    "budget_consumed": record["budget_consumed"],
                    "termination_reason": record["termination_reason"],
                    "boundary_diagnostic_error": record["boundary_diagnostic_error"],
                    "macro_f1": metrics.get("macro_f1"),
                    "balanced_accuracy": metrics.get("balanced_accuracy"),
                    "log_loss": metrics.get("log_loss"),
                    "multiclass_brier_score": metrics.get("multiclass_brier_score"),
                    "runtime_seconds_total": record["runtime_seconds"]["total"],
                }
            )
    aggregate_metrics = (
        "boundary_diagnostic_error",
        "macro_f1",
        "balanced_accuracy",
        "log_loss",
        "multiclass_brier_score",
    )
    with (output / "strategy-aggregate.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=(
                "strategy",
                "metric",
                "n_valid",
                "mean",
                "sample_sd",
                "min",
                "max",
            ),
        )
        writer.writeheader()
        for strategy in STRATEGIES:
            strategy_records = [item for item in records if item["strategy"] == strategy]
            for metric in aggregate_metrics:
                values = [
                    item["boundary_diagnostic_error"]
                    if metric == "boundary_diagnostic_error"
                    else item["holdout_metrics"].get(metric)
                    for item in strategy_records
                ]
                numeric = [value for value in values if isinstance(value, int | float)]
                writer.writerow(
                    {
                        "strategy": strategy,
                        "metric": metric,
                        "n_valid": len(numeric),
                        "mean": statistics.mean(numeric) if numeric else "",
                        "sample_sd": statistics.stdev(numeric) if len(numeric) > 1 else "",
                        "min": min(numeric) if numeric else "",
                        "max": max(numeric) if numeric else "",
                    }
                )
    print(json.dumps({"output": str(output), "trials": len(records)}, indent=2))


if __name__ == "__main__":
    main()
