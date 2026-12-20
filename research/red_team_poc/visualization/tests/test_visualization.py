from __future__ import annotations

import csv
from pathlib import Path
from types import SimpleNamespace

import pytest

from research.red_team_poc.visualization.src.aggregation import metric_values, summarize
from research.red_team_poc.visualization.src.data_loader import (
    DEFAULT_STUDY_ROOT,
    _load_trials,
    _optional_float,
    load_study,
)
from research.red_team_poc.visualization.src.statistical_analysis import (
    paired_differences,
)
from research.red_team_poc.visualization.src.validation import (
    BENCHMARKS,
    BUDGETS,
    SEEDS,
    STRATEGIES,
    validate_manifest,
    validate_trial_inventory,
)


def _manifest() -> dict:
    return {
        "study": "final_30_paired_seed_v1",
        "study_status": "Internal synthetic development study — formal research protocol approval pending.",
        "status": "COMPLETE",
        "planned_trials": 720,
        "completed_trials": 720,
        "benchmarks": list(BENCHMARKS),
        "strategies": list(STRATEGIES),
        "budgets": list(BUDGETS),
        "seeds": list(SEEDS),
        "completed_cells": [f"{b}/budget_{n}" for b in BENCHMARKS for n in BUDGETS],
    }


def test_manifest_rejects_wrong_study_status() -> None:
    manifest = _manifest()
    validate_manifest(manifest)
    manifest["study_status"] = "Approved confirmatory study"
    with pytest.raises(ValueError, match="study_status"):
        validate_manifest(manifest)


def test_trial_inventory_detects_missing_duplicate_and_unexpected() -> None:
    expected = {("linear", 20, "random", 202801), ("linear", 20, "grid", 202801)}
    with pytest.raises(ValueError, match="duplicate"):
        validate_trial_inventory([("linear", 20, "random", 202801)] * 2, expected)
    with pytest.raises(ValueError, match="missing"):
        validate_trial_inventory([("linear", 20, "random", 202801)], expected)
    with pytest.raises(ValueError, match="unexpected"):
        validate_trial_inventory(
            [("linear", 20, "random", 202801), ("linear", 20, "grid", 202801), ("linear", 40, "grid", 202801)],
            expected,
        )


def test_undefined_values_stay_unavailable() -> None:
    assert _optional_float(None, "metric") is None
    assert _optional_float("", "metric") is None
    assert _optional_float("0.125", "metric") == 0.125
    with pytest.raises(ValueError, match="finite"):
        _optional_float("nan", "metric")
    assert summarize([None, 0.2, 0.4]).n_valid == 2
    assert summarize([None, None]).mean is None


def test_csv_loader_keeps_blank_metrics_null(tmp_path: Path) -> None:
    path = tmp_path / "final_trials.csv"
    headers = [
        "benchmark", "budget", "strategy", "seed", "evaluation_attempts",
        "completed_executions", "common_boundary_error", "native_boundary_error",
        "macro_f1", "balanced_accuracy", "runtime_total_seconds",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerow({
            "benchmark": "nonlinear", "budget": 20, "strategy": "random", "seed": 202821,
            "evaluation_attempts": 20, "completed_executions": 20, "common_boundary_error": "",
            "native_boundary_error": "", "macro_f1": 0.8, "balanced_accuracy": 0.8,
            "runtime_total_seconds": 0.4,
        })
    row = _load_trials(path)[0]
    assert row["common_boundary_error"] is None
    assert row["native_boundary_error"] is None
    assert row["macro_f1"] == 0.8


def test_paired_differences_match_same_seed_and_skip_unavailable() -> None:
    trials = [
        {"benchmark": "linear", "budget": 20, "strategy": "grid", "seed": 202801, "common_boundary_error": 0.1},
        {"benchmark": "linear", "budget": 20, "strategy": "gpc_boundary", "seed": 202801, "common_boundary_error": 0.08},
        {"benchmark": "linear", "budget": 20, "strategy": "grid", "seed": 202802, "common_boundary_error": 0.1},
        {"benchmark": "linear", "budget": 20, "strategy": "gpc_boundary", "seed": 202802, "common_boundary_error": None},
    ]
    contrast = paired_differences(
        trials,
        benchmark="linear",
        budget=20,
        strategy="gpc_boundary",
        baseline="grid",
    )
    assert contrast.n_pairs == 1
    assert contrast.differences == ((202801, pytest.approx(-0.02)),)


def test_seed_order_and_grid_rows_are_not_interpreted_as_variability() -> None:
    rows = [
        {"benchmark": "linear", "budget": 20, "strategy": "grid", "seed": seed, "common_boundary_error": 0.1}
        for seed in (202802, 202801)
    ]
    values = metric_values(rows, "linear", 20, "grid", "common_boundary_error")
    assert values == [0.1, 0.1]
    assert summarize(values).sample_sd == 0.0


def test_completed_study_loads_and_preserves_missing_transition() -> None:
    if not DEFAULT_STUDY_ROOT.is_dir():
        pytest.skip("local completed study artifacts are not present")
    data = load_study()
    assert len(data.trials) == 720
    assert len(data.metrics_by_key) == 720
    missing = data.metrics_by_key[("nonlinear", 20, "random", 202821)]
    assert missing["common_boundary_error"] is None
    assert "transition" in missing["common_boundary_error_unavailable_reason"]


def test_space_filling_outputs_and_original_study_integrity_are_present() -> None:
    import json

    from research.red_team_poc.run_space_filling_extension import directory_fingerprint

    root = Path(__file__).resolve().parents[2]
    extension = root / "results" / "space_filling_extension_v1"
    output = root / "visualization" / "outputs"
    manifest = json.loads((extension / "manifest.json").read_text(encoding="utf-8"))
    current = directory_fingerprint(root / "results" / "final_30_paired_seed_v1")
    assert manifest["completed_trials"] == 360
    assert manifest["completed_evaluation_attempts"] == 14_400
    assert manifest["original_study_fingerprint_before_extension"] == current
    assert manifest["original_study_fingerprint_after_extension"] == current
    extension_output = output / "space_filling_extension"
    study_output = output / "02_space_filling_extension"
    for stem, category in (
        ("candidate_distributions", "01_sampling_and_coverage"),
        ("space_filling_diagnostics", "01_sampling_and_coverage"),
        ("common_boundary_error", "02_boundary_discovery"),
        ("boundary_discovery", "02_boundary_discovery"),
        ("classification_performance", "03_classification_performance"),
        ("holdout_confusion_matrices_budget40", "03_classification_performance"),
        ("paired_differences", "04_statistical_comparison"),
        ("computational_efficiency", "05_computational_efficiency"),
    ):
        assert (study_output / category / f"{stem}.pdf").is_file()
    assert (extension_output / "six_strategy_summary.csv").is_file()
    assert (extension_output / "paired_contrasts.csv").is_file()
    assert (extension_output / "holdout_confusions.csv").is_file()


def test_plot_and_vector_export(tmp_path: Path) -> None:
    matplotlib = pytest.importorskip("matplotlib")
    del matplotlib
    from research.red_team_poc.visualization.src.boundary_plots import (
        plot_boundary_error,
    )

    rows = [
        {
            "benchmark": benchmark,
            "budget": budget,
            "strategy": strategy,
            "seed": 202801 + repeat,
            "common_boundary_error": 0.2 if strategy == "random" else 0.1,
            "native_boundary_error": 0.21 if strategy == "random" else 0.11,
        }
        for benchmark in BENCHMARKS
        for budget in BUDGETS
        for strategy in STRATEGIES
        for repeat in range(2)
    ]
    data = SimpleNamespace(trials=rows)
    paths = plot_boundary_error(data, tmp_path, "common_boundary_error")
    assert {path.suffix for path in paths} == {".pdf"}
    assert all(path.is_file() and path.stat().st_size > 1000 for path in paths)
