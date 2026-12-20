"""Validated six-strategy exploratory analysis for the space-filling extension."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import statistics
import sys
import warnings
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import qmc, t

from .data_loader import DEFAULT_STUDY_ROOT, REPOSITORY_ROOT, load_study
from .plot_style import (
    ALL_STRATEGY_ORDER,
    BUDGETS,
    CLASS_COLORS,
    STRATEGY_COLORS,
    STRATEGY_LABELS,
    apply_style,
    export_figure,
)

RESULTS_ROOT = REPOSITORY_ROOT / "research" / "red_team_poc" / "results"
EXTENSION_ROOT = RESULTS_ROOT / "space_filling_extension_v1"
OUTPUT_ROOT = REPOSITORY_ROOT / "research" / "red_team_poc" / "visualization" / "outputs" / "space_filling_extension"
BENCHMARKS = ("linear", "nonlinear")
SEEDS = tuple(range(202801, 202831))
STATUS = "Internal synthetic development study — formal research protocol approval pending."


def _load_compatible_rows() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    original = load_study(DEFAULT_STUDY_ROOT)
    extension_manifest = json.loads((EXTENSION_ROOT / "manifest.json").read_text(encoding="utf-8"))
    for field in ("study_status", "benchmarks", "budgets", "seeds", "candidate_pool_resolution", "holdout_resolution"):
        if original.manifest.get(field) != extension_manifest.get(field):
            raise ValueError(f"cannot combine incompatible study manifests: {field} differs")
    if original.manifest.get("benchmark_versions") != extension_manifest.get("benchmark_versions"):
        raise ValueError("benchmark version definitions are incompatible")
    if original.manifest.get("status") != "COMPLETE" or extension_manifest.get("status") != "COMPLETE":
        raise ValueError("both datasets must be complete before combined analysis")
    original_fp = extension_manifest.get("original_study_fingerprint_before_extension")
    if original_fp is None or original_fp != extension_manifest.get("original_study_fingerprint_after_extension"):
        raise ValueError("extension manifest does not verify original-study integrity")

    rows: list[dict[str, Any]] = []
    compatibility: dict[tuple[str, str], dict[str, Any]] = {}
    for study_name, root, csv_name in (
        ("final_30_paired_seed_v1", DEFAULT_STUDY_ROOT, "final_trials.csv"),
        ("space_filling_extension_v1", EXTENSION_ROOT, "final_trials.csv"),
    ):
        with (root / csv_name).open(encoding="utf-8", newline="") as stream:
            csv_rows = list(csv.DictReader(stream))
        for raw in csv_rows:
            row: dict[str, Any] = {key: value for key, value in raw.items()}
            for field in ("budget", "seed", "evaluation_attempts", "completed_executions"):
                row[field] = int(row[field])
            for field in raw:
                if field not in {"benchmark", "strategy", "budget", "seed"}:
                    try:
                        row[field] = None if raw[field] == "" else float(raw[field])
                    except (ValueError, TypeError):
                        pass
            row["dataset"] = study_name
            metric_path = root / row["benchmark"] / f"budget_{row['budget']}" / f"{row['strategy']}-seed{row['seed']}-metrics.json"
            row["metrics"] = json.loads(metric_path.read_text(encoding="utf-8"))
            workflow_path = metric_path.with_name(f"{row['strategy']}-seed{row['seed']}-workflow.json")
            row["workflow_path"] = workflow_path
            workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
            observation_versions = sorted({item.get("evaluator_version") for item in workflow.get("observations", [])})
            compatibility.setdefault((study_name, row["benchmark"]), {
                "benchmark_version": workflow.get("config", {}).get("benchmark_version"),
                "evaluator_versions": observation_versions,
                "common_representation": row["metrics"].get("common_boundary_estimate", {}).get("representation_version"),
                "common_estimator": row["metrics"].get("common_boundary_estimate", {}).get("estimator_version"),
                "holdout_provenance": row["metrics"].get("holdout_provenance"),
                "holdout_resolution": row["metrics"].get("holdout_metrics", {}).get("holdout_resolution"),
            })
            row["safe_observations"] = sum(item.get("classification") == "SAFE" for item in workflow.get("observations", []))
            row["warning_observations"] = sum(item.get("classification") == "WARNING" for item in workflow.get("observations", []))
            row["failure_observations"] = sum(item.get("classification") == "FAILURE" for item in workflow.get("observations", []))
            expected_version = "synthetic-2d-v1" if row["benchmark"] == "linear" else "synthetic-nonlinear-2d-v1"
            if workflow.get("config", {}).get("benchmark_version") != expected_version:
                raise ValueError(f"benchmark version mismatch for {study_name}/{row['benchmark']}/{row['strategy']}/{row['seed']}")
            if "space_filling_metrics" not in row["metrics"]:
                space = workflow["config"]["space"]
                points = np.asarray([
                    [
                        (candidate["candidate"]["x1"] - space["x1_bounds"][0]) / (space["x1_bounds"][1] - space["x1_bounds"][0]),
                        (candidate["candidate"]["x2"] - space["x2_bounds"][0]) / (space["x2_bounds"][1] - space["x2_bounds"][0]),
                    ]
                    for candidate in workflow["candidates"] if candidate.get("budget_consumed")
                ])
                delta = points[:, None, :] - points[None, :, :]
                distances = np.sqrt(np.sum(delta * delta, axis=2)); distances[np.diag_indices_from(distances)] = np.inf
                cells = {(min(4, int(x * 5)), min(4, int(y * 5))) for x, y in points}
                row["metrics"]["space_filling_metrics"] = {
                    "minimum_pairwise_distance_normalized": float(distances.min()) if len(points) > 1 else None,
                    "centered_discrepancy": float(qmc.discrepancy(points)) if len(points) else None,
                    "coverage_fraction_5x5": len(cells) / 25,
                }
            rows.append(row)
    for benchmark in BENCHMARKS:
        original_config = compatibility[("final_30_paired_seed_v1", benchmark)]
        extension_config = compatibility[("space_filling_extension_v1", benchmark)]
        if original_config != extension_config:
            raise ValueError(f"cannot combine incompatible evaluator, estimator, or holdout configuration for {benchmark}")
    expected = {
        (benchmark, budget, strategy, seed)
        for benchmark in BENCHMARKS
        for budget in BUDGETS
        for strategy in ALL_STRATEGY_ORDER
        for seed in SEEDS
    }
    actual = [(r["benchmark"], r["budget"], r["strategy"], r["seed"]) for r in rows]
    if len(actual) != 1080 or len(set(actual)) != 1080 or set(actual) != expected:
        raise ValueError("combined dataset trial identities are incomplete, duplicated, or unexpected")
    return rows, {"original": original.manifest, "extension": extension_manifest}


def _value(row: dict[str, Any], metric: str) -> float | None:
    metrics = row["metrics"]
    if metric == "both_transitions_discovered":
        value = metrics.get("common_transition_discovery", {}).get("both_transitions_discovered")
        return None if value is None else float(value)
    if metric in {"macro_f1", "balanced_accuracy", "log_loss", "multiclass_brier_score"}:
        return metrics.get("holdout_metrics", {}).get(metric)
    if metric.startswith("recall_"):
        label = metric.removeprefix("recall_").upper()
        return metrics.get("holdout_metrics", {}).get("per_class_recall", {}).get(label)
    if metric in {"search_runtime_seconds", "holdout_scoring_runtime_seconds", "boundary_scoring_runtime_seconds"}:
        key = {
            "search_runtime_seconds": "workflow_including_adaptive_fits",
            "holdout_scoring_runtime_seconds": "final_holdout_scoring",
            "boundary_scoring_runtime_seconds": "common_and_native_boundary_scoring",
        }[metric]
        return metrics.get("runtime_seconds", {}).get(key)
    if metric.startswith("space_"):
        return metrics.get("space_filling_metrics", {}).get(metric.removeprefix("space_"))
    if metric in metrics:
        return metrics.get(metric)
    return row.get(metric)


def _stats(values: list[float | None]) -> dict[str, Any]:
    valid = [float(x) for x in values if x is not None and math.isfinite(float(x))]
    return {
        "n_valid": len(valid), "n_missing": len(values) - len(valid),
        "mean": statistics.mean(valid) if valid else None,
        "median": statistics.median(valid) if valid else None,
        "sample_sd": statistics.stdev(valid) if len(valid) > 1 else None,
    }


def _write_summary(rows: list[dict[str, Any]]) -> None:
    metrics = (
        "common_boundary_error", "both_transitions_discovered", "macro_f1", "balanced_accuracy",
        "recall_safe", "recall_warning", "recall_failure", "log_loss", "multiclass_brier_score",
        "runtime_total_seconds", "search_runtime_seconds", "boundary_scoring_runtime_seconds",
        "holdout_scoring_runtime_seconds", "space_minimum_pairwise_distance_normalized",
        "space_centered_discrepancy", "space_coverage_fraction_5x5",
        "failed_executions", "not_evaluable_observations", "safe_observations",
        "warning_observations", "failure_observations", "workflow_convergence_warning_count",
        "scoring_convergence_warning_count",
    )
    path = OUTPUT_ROOT / "six_strategy_summary.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=("benchmark", "budget", "strategy", "metric", "n_valid", "n_missing", "mean", "median", "sample_sd"))
        writer.writeheader()
        for benchmark in BENCHMARKS:
            for budget in BUDGETS:
                for strategy in ALL_STRATEGY_ORDER:
                    selected = [r for r in rows if (r["benchmark"], r["budget"], r["strategy"]) == (benchmark, budget, strategy)]
                    for metric in metrics:
                        writer.writerow({"benchmark": benchmark, "budget": budget, "strategy": strategy, "metric": metric, **_stats([_value(r, metric) for r in selected])})

    pairs_path = OUTPUT_ROOT / "paired_contrasts.csv"
    comparison_metrics = ("common_boundary_error", "both_transitions_discovered", "macro_f1", "balanced_accuracy", "runtime_total_seconds")
    with pairs_path.open("w", encoding="utf-8", newline="") as stream:
        columns = ("benchmark", "budget", "candidate", "baseline", "metric", "n_pairs", "mean_difference", "sample_sd", "unadjusted_95pct_t_low", "unadjusted_95pct_t_high", "grid_deterministic_note")
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for benchmark in BENCHMARKS:
            for budget in BUDGETS:
                for index, candidate in enumerate(ALL_STRATEGY_ORDER):
                    for baseline in ALL_STRATEGY_ORDER[index + 1:]:
                        left = {r["seed"]: r for r in rows if r["benchmark"] == benchmark and r["budget"] == budget and r["strategy"] == candidate}
                        right = {r["seed"]: r for r in rows if r["benchmark"] == benchmark and r["budget"] == budget and r["strategy"] == baseline}
                        for metric in comparison_metrics:
                            differences = [
                                float(_value(left[seed], metric)) - float(_value(right[seed], metric))
                                for seed in SEEDS
                                if seed in left and seed in right
                                and _value(left[seed], metric) is not None
                                and _value(right[seed], metric) is not None
                            ]
                            mean = statistics.mean(differences) if differences else None
                            sd = statistics.stdev(differences) if len(differences) > 1 else None
                            if len(differences) > 1:
                                margin = float(t.ppf(0.975, len(differences) - 1)) * sd / math.sqrt(len(differences))
                                low, high = mean - margin, mean + margin
                            else:
                                low = high = None
                            writer.writerow({
                                "benchmark": benchmark, "budget": budget, "candidate": candidate,
                                "baseline": baseline, "metric": metric, "n_pairs": len(differences),
                                "mean_difference": mean, "sample_sd": sd,
                                "unadjusted_95pct_t_low": low, "unadjusted_95pct_t_high": high,
                                "grid_deterministic_note": "Grid is one fixed path repeated across seed labels; contrasts vs Grid are descriptive paired differences, not 30 independent Grid runs.",
                            })


def _write_findings_report(rows: list[dict[str, Any]]) -> None:
    lines = [
        "# Space-Filling Extension — Preliminary Findings",
        "",
        f"**Status:** {STATUS} OD-01, OD-09 and OD-10 remain open.",
        "",
        "This report describes a synthetic internal development study only. The extension adds 360 trials / 14,400 attempts to the preserved 720-trial original. The combined 1,080-trial analysis is exploratory; intervals are unadjusted and do not establish superiority or production/real-world safety evidence.",
        "",
        "Integrity note: the extension-run original-tree fingerprint matched before and after (2,889 files / 170,684,022 bytes, SHA-256 `d5f2de9b527922e8469eeb322c614fa2d9231e794e7b5b5727315b2fb77c81b6`). The earlier recorded `790ad470…` value could not be reproduced with its documented procedure; all original files are Git-tracked and the original path has no reported changes. Its earlier exact hash implementation/per-file baseline is unavailable, so this checksum discrepancy alone does not show altered artifacts. See the protocol reconciliation note.",
        "",
        "## Mean common observation-only boundary error",
        "",
        "Lower is better. Each cell uses the 30 paired seed identifiers where the metric is available; `n` is the valid count.",
        "",
        "| Benchmark / budget | Random | Grid | Sobol | LHS | GPC uncertainty | GPC boundary | Lowest mean |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for benchmark in BENCHMARKS:
        for budget in BUDGETS:
            cell = [r for r in rows if r["benchmark"] == benchmark and r["budget"] == budget]
            cells = {}
            for strategy in ALL_STRATEGY_ORDER:
                vals = [_value(r, "common_boundary_error") for r in cell if r["strategy"] == strategy]
                cells[strategy] = _stats(vals)
            ranked = [(value["mean"], strategy) for strategy, value in cells.items() if value["mean"] is not None]
            winner = min(ranked)[1] if ranked else "Unavailable"
            formatted = [f"{cells[s]['mean']:.3f} (n={cells[s]['n_valid']})" if cells[s]["mean"] is not None else "—" for s in ALL_STRATEGY_ORDER]
            lines.append(f"| {benchmark.title()} / {budget} | " + " | ".join(formatted) + f" | {STRATEGY_LABELS.get(winner, winner)} |")
    lines.extend([
        "",
        "## Interpretation",
        "",
        "- The lowest cell mean is descriptive and does not imply a statistically established winner.",
        "- Discovery, classification, runtime components and spacing diagnostics are summarized in `six_strategy_summary.csv`; seed-paired differences and unadjusted 95% t intervals are in `paired_contrasts.csv`.",
        "- Grid is deterministic at a fixed benchmark and budget. Its repeated seed rows are not independent Grid trajectories.",
        "- Search/workflow time and common post-trial holdout scoring time are plotted separately. The holdout classifier is shared post-trial scoring and is not part of Sobol/LHS candidate selection.",
        "- Reconstructed holdout confusion matrices are checked against recorded holdout scores; the budget-40 six-strategy figure is illustrative and exact counts for every benchmark/budget/strategy are in `holdout_confusions.csv`.",
        "- Sobol and LHS are compared as complete non-adaptive search packages. Matching seed numbers do not mean they sampled matching coordinates.",
        "- Two synthetic benchmarks do not establish behavior on arbitrary parameter spaces or real driving scenarios.",
        "",
        "## Figures",
        "",
        "Each figure is exported as a vector PDF: `candidate_distributions`, `common_boundary_error`, `boundary_discovery`, `classification_performance`, `holdout_confusion_matrices_budget40`, `computational_efficiency`, `space_filling_diagnostics`, and `paired_differences`. Confusion matrix counts for all budgets are in `holdout_confusions.csv` and its JSON companion.",
    ])
    (OUTPUT_ROOT / "findings_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _confusion_matrices(rows: list[dict[str, Any]], manifests: dict[str, Any]) -> dict[tuple[str, int, str], np.ndarray]:
    """Reuse cached original holdout matrices and reconstruct extension scoring only."""
    from .classification_replay import replay_confusions
    from .data_loader import load_study
    from .plot_style import CLASS_ORDER

    original_data = load_study(DEFAULT_STUDY_ROOT)
    original_cache = REPOSITORY_ROOT / "research" / "red_team_poc" / "visualization" / "outputs" / "reconstructed_holdout_confusions.json"
    matrices = replay_confusions(original_data, cache_path=original_cache)
    cache_payload = json.loads(original_cache.read_text(encoding="utf-8"))
    if cache_payload.get("trials_replayed") != 720:
        raise ValueError("cached original holdout confusion reconstruction is incomplete")
    extension_cache_path = OUTPUT_ROOT / "holdout_confusions.json"
    if extension_cache_path.is_file():
        try:
            extension_cache = json.loads(extension_cache_path.read_text(encoding="utf-8"))
            extension_keys = {
                (b, n, s) for b in BENCHMARKS for n in BUDGETS for s in ("sobol", "latin_hypercube")
            }
            cached = {
                (item["benchmark"], int(item["budget"]), item["strategy"]): np.asarray(item["counts"], dtype=np.int64)
                for item in extension_cache["matrices"]
                if item["strategy"] in {"sobol", "latin_hypercube"}
            }
            if (
                extension_cache.get("trials_replayed") == 360
                and set(cached) == extension_keys
                and all(matrix.shape == (3, 3) and int(matrix.sum()) == 30 * 961 for matrix in cached.values())
            ):
                matrices.update(cached)
                return matrices
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            pass

    source_environment = manifests["extension"]["source_environment"]
    for name in ("python", "numpy", "scipy", "scikit_learn"):
        if source_environment.get(name) is None:
            raise ValueError(f"extension manifest lacks {name} provenance for holdout reconstruction")
    backend_root = REPOSITORY_ROOT / "backend"
    research_root = REPOSITORY_ROOT / "research" / "red_team_poc"
    for path in (backend_root, research_root):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    import scipy
    import sklearn
    from app.modules.agents.red_team.algorithms.gpc_model import (
        GaussianProcessClassifierModel,
    )
    from app.modules.agents.red_team.domain import (
        Candidate,
        Classification,
        Observation,
        ParameterSpace,
    )
    from holdout import build_reference_holdout, classification_metrics
    from sklearn.exceptions import ConvergenceWarning

    actual_environment = {
        "python": ".".join(map(str, sys.version_info[:3])),
        "numpy": np.__version__, "scipy": scipy.__version__, "scikit_learn": sklearn.__version__,
    }
    if any(source_environment.get(name) != value for name, value in actual_environment.items()):
        raise RuntimeError("extension scoring reconstruction environment differs from the recorded environment")
    for relative, expected_hash in source_environment.get("source_sha256", {}).items():
        normalized = relative.replace("\\", "/")
        if normalized.endswith(("algorithms/gpc_model.py", "holdout.py", "infrastructure/synthetic/reference.py")):
            source = REPOSITORY_ROOT / Path(normalized)
            if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != expected_hash:
                raise RuntimeError(f"extension holdout reconstruction source changed: {relative}")

    extension_matrices = {
        (benchmark, budget, strategy): np.zeros((3, 3), dtype=np.int64)
        for benchmark in BENCHMARKS for budget in BUDGETS for strategy in ("sobol", "latin_hypercube")
    }
    for index, row in enumerate((r for r in rows if r["dataset"] == "space_filling_extension_v1"), start=1):
        key = (row["benchmark"], row["budget"], row["strategy"], row["seed"])
        workflow = json.loads(row["workflow_path"].read_text(encoding="utf-8"))
        metrics = row["metrics"]
        model_config = metrics.get("model_configuration", {})
        if model_config.get("random_state") != row["seed"] or model_config.get("class_order") != list(CLASS_ORDER):
            raise ValueError(f"extension holdout model provenance mismatch for {key}")
        config = workflow["config"]
        space_data = config["space"]
        space = ParameterSpace(tuple(space_data["x1_bounds"]), tuple(space_data["x2_bounds"]), space_data["version"])
        observations = [
            Observation(
                candidate_sequence=item["candidate_sequence"],
                candidate=Candidate(item["candidate"]["x1"], item["candidate"]["x2"]),
                classification=Classification(item["classification"]),
                evaluator_version=item["evaluator_version"],
                provenance=item.get("provenance", "SYNTHETIC"),
            )
            for item in workflow["observations"]
        ]
        classifier = GaussianProcessClassifierModel(space, random_state=row["seed"])
        if classifier.version != model_config.get("model_version"):
            raise RuntimeError(f"extension holdout model version mismatch for {key}")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            classifier.fit(observations)
            resolution = metrics["holdout_metrics"]["holdout_resolution"]
            holdout = build_reference_holdout(config["benchmark_version"], space, tuple(resolution))
            probabilities = classifier.predict_proba(holdout.points)
        reconstructed = classification_metrics(holdout, probabilities)
        for field in ("macro_f1", "balanced_accuracy", "log_loss", "multiclass_brier_score"):
            if not np.isclose(reconstructed[field], metrics["holdout_metrics"][field], rtol=1e-10, atol=1e-12):
                raise ValueError(f"extension reconstructed {field} differs from recorded value for {key}")
        for label, recall in reconstructed["per_class_recall"].items():
            if not np.isclose(recall, metrics["holdout_metrics"]["per_class_recall"][label], rtol=1e-10, atol=1e-12):
                raise ValueError(f"extension reconstructed {label} recall differs from recorded value for {key}")
        actual = np.asarray([label.value for label in holdout.labels])
        predicted = np.asarray([CLASS_ORDER[i] for i in np.argmax(probabilities, axis=1)])
        matrix = extension_matrices[(row["benchmark"], row["budget"], row["strategy"])]
        for true_i, true_label in enumerate(CLASS_ORDER):
            for pred_i, pred_label in enumerate(CLASS_ORDER):
                matrix[true_i, pred_i] += int(np.sum((actual == true_label) & (predicted == pred_label)))
        if index % 60 == 0:
            print(f"[holdout replay {index}/360]", flush=True)
    matrices.update(extension_matrices)
    payload = {
        "provenance": "Reconstructed post-trial synthetic holdout predictions; no search trials rerun.",
        "classification": STATUS,
        "trials_replayed": 360,
        "original_cache_trials_replayed": 720,
        "class_order": list(CLASS_ORDER),
        "matrices": [
            {"benchmark": b, "budget": n, "strategy": s, "seed_fits": 30, "samples_per_fit": 961, "counts": matrices[(b, n, s)].tolist()}
            for b in BENCHMARKS for n in BUDGETS for s in ALL_STRATEGY_ORDER
        ],
    }
    (OUTPUT_ROOT / "holdout_confusions.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    with (OUTPUT_ROOT / "holdout_confusions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=("benchmark", "budget", "strategy", "true_class", "predicted_class", "count", "row_normalized_fraction"))
        writer.writeheader()
        for b in BENCHMARKS:
            for n in BUDGETS:
                for s in ALL_STRATEGY_ORDER:
                    matrix = matrices[(b, n, s)]
                    totals = matrix.sum(axis=1)
                    for true_i, true_label in enumerate(CLASS_ORDER):
                        for pred_i, pred_label in enumerate(CLASS_ORDER):
                            writer.writerow({"benchmark": b, "budget": n, "strategy": s, "true_class": true_label, "predicted_class": pred_label, "count": int(matrix[true_i, pred_i]), "row_normalized_fraction": float(matrix[true_i, pred_i] / totals[true_i]) if totals[true_i] else None})
    return matrices


def _make_figures(rows: list[dict[str, Any]]) -> None:
    apply_style()
    output = OUTPUT_ROOT

    # Representative matched candidate distributions, from each dataset's own trial.
    fig, axes = plt.subplots(2, 3, figsize=(12, 7), sharex=True, sharey=True)
    benchmark, budget, seed = "linear", 40, 202801
    for ax, strategy in zip(axes.flat, ALL_STRATEGY_ORDER, strict=True):
        row = next(r for r in rows if (r["benchmark"], r["budget"], r["strategy"], r["seed"]) == (benchmark, budget, strategy, seed))
        workflow = json.loads(row["workflow_path"].read_text(encoding="utf-8"))
        observed = {int(item["candidate_sequence"]): item["classification"] for item in workflow["observations"]}
        for label, color in CLASS_COLORS.items():
            points = [c["candidate"] for c in workflow["candidates"] if observed.get(c["sequence"]) == label]
            if points:
                ax.scatter([p["x1"] for p in points], [p["x2"] for p in points], s=20, color=color, label=label.title(), edgecolor="white", linewidth=0.3)
        ax.set_title(STRATEGY_LABELS[strategy])
        ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_xlabel("Normalized x1"); ax.set_ylabel("Normalized x2")
    axes.flat[0].legend(frameon=False, fontsize=7)
    fig.suptitle("Recorded candidate distributions · Linear · budget 40 · seed 202801")
    export_figure(fig, output, "candidate_distributions")

    def metric_lines(metric: str, title: str, ylabel: str, stem: str, discovery: bool = False):
        fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2), sharey=discovery)
        for ax, benchmark in zip(axes, BENCHMARKS, strict=True):
            for strategy in ALL_STRATEGY_ORDER:
                means, spread = [], []
                for budget in BUDGETS:
                    selected = [r for r in rows if (r["benchmark"], r["budget"], r["strategy"]) == (benchmark, budget, strategy)]
                    vals = [_value(r, metric) for r in selected]
                    valid = [float(v) for v in vals if v is not None]
                    means.append(statistics.mean(valid) if valid else np.nan)
                    spread.append(statistics.stdev(valid) if len(valid) > 1 else 0)
                ax.errorbar(BUDGETS, means, yerr=spread, marker="o", capsize=2, color=STRATEGY_COLORS[strategy], label=STRATEGY_LABELS[strategy])
            ax.set_title(benchmark.title()); ax.set_xlabel("Evaluation-attempt budget"); ax.set_xticks(BUDGETS); ax.set_ylabel(ylabel)
            if discovery: ax.set_ylim(-0.03, 1.03)
        axes[-1].legend(frameon=False, fontsize=7, loc="best")
        fig.suptitle(title)
        export_figure(fig, output, stem)

    metric_lines("common_boundary_error", "Common observation-only boundary error (mean ± SD)", "Boundary error", "common_boundary_error")
    metric_lines("both_transitions_discovered", "Discovery of both adjacent class transitions", "Trials discovering both / valid trials", "boundary_discovery", True)

    # Classification panels, with matched axes and uncertainty bars.
    fig, axes = plt.subplots(2, 3, figsize=(13, 7), sharex=True)
    for ax, (metric, title) in zip(axes.flat, (("macro_f1", "Macro-F1"), ("balanced_accuracy", "Balanced accuracy"), ("recall_safe", "SAFE recall"), ("recall_warning", "WARNING recall"), ("recall_failure", "FAILURE recall"), ("log_loss", "Log loss")), strict=True):
        for strategy in ALL_STRATEGY_ORDER:
            values = []
            for budget in BUDGETS:
                for benchmark in BENCHMARKS:
                    cell = [_value(r, metric) for r in rows if (r["benchmark"], r["budget"], r["strategy"]) == (benchmark, budget, strategy)]
                    valid = [v for v in cell if v is not None]
                    values.append(statistics.mean(valid) if valid else np.nan)
            ax.plot(range(1, 7), values, marker="o", label=STRATEGY_LABELS[strategy], color=STRATEGY_COLORS[strategy])
        ax.set_title(title); ax.set_xticks(range(1, 7), [f"{b}\n{n}" for n in BUDGETS for b in ("L", "N")]); ax.set_xlabel("Benchmark (L=Linear, N=Nonlinear) / budget")
    axes.flat[0].legend(frameon=False, fontsize=7)
    fig.suptitle("Common post-trial holdout classification metrics (cell means)")
    export_figure(fig, output, "classification_performance")

    # Search and common holdout costs are split; original/extension timers share labels.
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2))
    for ax, metric, title in zip(axes, ("search_runtime_seconds", "holdout_scoring_runtime_seconds"), ("Search / workflow overhead", "Post-trial holdout scoring"), strict=True):
        for strategy in ALL_STRATEGY_ORDER:
            xs = []; ys = []
            for benchmark in BENCHMARKS:
                for budget in BUDGETS:
                    selected = [r for r in rows if (r["benchmark"], r["budget"], r["strategy"]) == (benchmark, budget, strategy)]
                    values = [_value(r, metric) for r in selected]
                    valid = [float(v) for v in values if v is not None]
                    xs.append((0 if benchmark == "linear" else 1) * 3 + BUDGETS.index(budget) + 1)
                    ys.append(statistics.mean(valid) if valid else np.nan)
            ax.plot(xs, ys, marker="o", label=STRATEGY_LABELS[strategy], color=STRATEGY_COLORS[strategy])
        ax.set_title(title); ax.set_xticks(range(1, 7), ["L20", "L40", "L60", "N20", "N40", "N60"]); ax.set_ylabel("Seconds")
    axes[1].legend(frameon=False, fontsize=7)
    fig.suptitle("Runtime components (mean per trial; components shown separately)")
    export_figure(fig, output, "computational_efficiency")

    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    diagnostics = (("space_coverage_fraction_5x5", "5×5 occupied-cell fraction"), ("space_minimum_pairwise_distance_normalized", "Minimum pairwise distance"), ("space_centered_discrepancy", "Centered discrepancy"))
    for ax, (metric, title) in zip(axes, diagnostics, strict=True):
        positions, labels, values, colors = [], [], [], []
        for pos, strategy in enumerate(ALL_STRATEGY_ORDER, 1):
            current = [_value(r, metric) for r in rows if r["strategy"] == strategy]
            current = [float(v) for v in current if v is not None]
            if current:
                positions.append(pos); labels.append(STRATEGY_LABELS[strategy]); values.append(current); colors.append(STRATEGY_COLORS[strategy])
        artists = ax.boxplot(values, positions=positions, patch_artist=True, showfliers=False)
        for box, color in zip(artists["boxes"], colors, strict=True): box.set_facecolor(color); box.set_alpha(0.7)
        ax.set_title(title); ax.set_xticks(positions, labels, rotation=25, ha="right")
    fig.suptitle("Space-filling diagnostics from recorded evaluated candidates · exploratory")
    export_figure(fig, output, "space_filling_diagnostics")

    comparisons = (("sobol", "random"), ("latin_hypercube", "random"), ("sobol", "grid"), ("latin_hypercube", "grid"), ("sobol", "latin_hypercube"), ("gpc_uncertainty", "sobol"), ("gpc_boundary", "latin_hypercube"))
    fig, axes = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
    for ax, benchmark in zip(axes, BENCHMARKS, strict=True):
        for index, (candidate, baseline) in enumerate(comparisons):
            diffs_by_budget = []
            for budget in BUDGETS:
                candidate_map = {r["seed"]: _value(r, "common_boundary_error") for r in rows if r["benchmark"] == benchmark and r["budget"] == budget and r["strategy"] == candidate}
                baseline_map = {r["seed"]: _value(r, "common_boundary_error") for r in rows if r["benchmark"] == benchmark and r["budget"] == budget and r["strategy"] == baseline}
                diffs_by_budget.append([candidate_map[s] - baseline_map[s] for s in SEEDS if candidate_map.get(s) is not None and baseline_map.get(s) is not None])
            means = [statistics.mean(vals) if vals else np.nan for vals in diffs_by_budget]
            sds = [statistics.stdev(vals) if len(vals) > 1 else 0 for vals in diffs_by_budget]
            offset = (index - (len(comparisons) - 1) / 2) * 0.035
            ax.errorbar(np.array(BUDGETS) + offset, means, yerr=sds, marker="o", capsize=2, label=f"{STRATEGY_LABELS[candidate]} − {STRATEGY_LABELS[baseline]}")
        ax.axhline(0, color="#333333", linewidth=0.8); ax.set_title(benchmark.title()); ax.set_ylabel("Paired common-error difference\n(negative favors first strategy)")
    axes[0].legend(ncol=2, fontsize=7, frameon=False)
    axes[-1].set_xticks(BUDGETS); axes[-1].set_xlabel("Budget · error bars show ±1 SD of paired differences")
    fig.suptitle("Exploratory paired contrasts · unadjusted, multiple comparisons not controlled")
    export_figure(fig, output, "paired_differences")


def _plot_confusions(matrices: dict[tuple[str, int, str], np.ndarray]) -> None:
    from .plot_style import CLASS_ORDER

    fig, axes = plt.subplots(2, 6, figsize=(16, 6))
    for row_index, benchmark in enumerate(BENCHMARKS):
        for strategy_index, strategy in enumerate(ALL_STRATEGY_ORDER):
            ax = axes[row_index, strategy_index]
            matrix = matrices[(benchmark, 40, strategy)].astype(float)
            totals = matrix.sum(axis=1, keepdims=True)
            normalized = np.divide(matrix, totals, out=np.zeros_like(matrix), where=totals != 0)
            ax.imshow(normalized, vmin=0, vmax=1, cmap="Blues")
            ax.set_title(f"{benchmark.title()} · {STRATEGY_LABELS[strategy]}", fontsize=8)
            ax.set_xticks(range(3), CLASS_ORDER, rotation=35, ha="right", fontsize=7)
            ax.set_yticks(range(3), CLASS_ORDER, fontsize=7)
            ax.set_xlabel("Predicted", fontsize=7)
            ax.set_ylabel("Reference", fontsize=7)
            for true_i in range(3):
                for pred_i in range(3):
                    ax.text(pred_i, true_i, f"{normalized[true_i, pred_i]:.2f}", ha="center", va="center", fontsize=7, color="#10243a")
    fig.suptitle("Reconstructed common post-trial holdout confusion matrices · budget 40\nRows normalized; reconstructed predictions verified against recorded metrics")
    export_figure(fig, OUTPUT_ROOT, "holdout_confusion_matrices_budget40")


def generate() -> Path:
    rows, manifests = _load_compatible_rows()
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    matrices = _confusion_matrices(rows, manifests)
    _write_summary(rows)
    _make_figures(rows)
    _plot_confusions(matrices)
    _write_findings_report(rows)
    summary = {
        "classification": STATUS,
        "original_trials": 720,
        "extension_trials": 360,
        "combined_trials": len(rows),
        "planned_attempts": 43200,
        "extension_execution_runtime_seconds": manifests["extension"]["runtime_seconds"],
        "extension_artifact_files": sum(path.is_file() for path in EXTENSION_ROOT.rglob("*")),
        "extension_artifact_bytes": sum(path.stat().st_size for path in EXTENSION_ROOT.rglob("*") if path.is_file()),
        "holdout_confusions": "720 original fits reused from validated cache; 360 extension holdout fits reconstructed and checked against saved metrics; no searches rerun",
        "strategies": list(ALL_STRATEGY_ORDER),
        "provenance": "Synthetic only; OD-01, OD-09, OD-10 remain open.",
        "interpretation": "Exploratory descriptive and paired analysis; intervals are unadjusted and not confirmatory.",
        "study_fingerprints_compatible": manifests["extension"]["original_study_fingerprint_before_extension"],
    }
    (OUTPUT_ROOT / "analysis_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Generated six-strategy analysis in {OUTPUT_ROOT}")
    return OUTPUT_ROOT


if __name__ == "__main__":
    generate()
