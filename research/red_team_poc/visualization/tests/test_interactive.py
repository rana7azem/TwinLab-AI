"""Integrity, deterministic replay, and prefix-only model-state checks."""

from __future__ import annotations

import copy
import itertools
import json
import shutil
from collections import Counter
from pathlib import Path

import pytest

from research.red_team_poc.visualization.src.interactive.catalog import (
    CombinedTrialCatalog,
    TrialCatalog,
)
from research.red_team_poc.visualization.src.interactive.replay import (
    reconstruct_model_state,
    verify_candidate_replay,
)


@pytest.fixture(scope="module")
def catalog() -> TrialCatalog:
    return TrialCatalog()


def test_catalog_loads_only_the_720_valid_trial_summaries(catalog: TrialCatalog) -> None:
    payload = catalog.catalog_payload()
    assert len(payload["experiments"]) == 720
    assert payload["completed_trials"] == 720
    assert len(catalog.by_key) == 720


def test_catalog_rejects_invalid_and_missing_trial_configurations(catalog: TrialCatalog) -> None:
    with pytest.raises(ValueError, match="invalid experiment configuration"):
        catalog.resolve("linear", 20, "random", 202900)


def test_combined_catalog_keeps_studies_separate_and_exposes_all_nine() -> None:
    catalog = CombinedTrialCatalog()
    payload = catalog.catalog_payload()
    assert payload["completed_trials"] == len(payload["experiments"]) == 1890
    assert payload["strategies"] == [
        "random", "grid", "sobol", "latin_hypercube",
        "gpc_uncertainty", "gpc_boundary", "rf_uncertainty",
        "rf_boundary", "adaptive_boundary_refinement",
    ]
    assert len(catalog.catalogs["final_30_paired_seed_v1"].by_key) == 720
    assert len(catalog.catalogs["space_filling_extension_v1"].by_key) == 360


def test_combined_main_study_resolves_algorithms_to_physical_datasets() -> None:
    catalog = CombinedTrialCatalog()
    payload = catalog.catalog_payload()
    combined = next(
        item for item in payload["datasets"]
        if item["id"] == "combined_main_study"
    )
    assert combined["completed_trials"] == 1620
    assert len(combined["strategies"]) == 9

    expected = {
        "random": "final_30_paired_seed_v1",
        "sobol": "space_filling_extension_v1",
        "rf_uncertainty": "adaptive_extension_v1",
    }
    for strategy, dataset in expected.items():
        selected = catalog.resolve(
            "linear", 20, strategy, 202801, "combined_main_study"
        )
        assert selected[4] == dataset


@pytest.mark.parametrize("benchmark", ["linear", "nonlinear"])
@pytest.mark.parametrize("strategy", ["sobol", "latin_hypercube"])
def test_space_filling_trials_load_and_replay_from_extension(benchmark: str, strategy: str) -> None:
    catalog = CombinedTrialCatalog()
    selected = catalog.resolve(benchmark, 20, strategy, 202801, "space_filling_extension_v1")
    trial = catalog.load_trial(selected)
    result = verify_candidate_replay(trial, catalog.manifest_for(selected))
    assert trial["dataset"] == "space_filling_extension_v1"
    assert result["status"] == "EXACT_REPLAY_VERIFIED"
    assert result["verified_candidates"] == 20
    assert "reference or holdout labels" in result["information_used_for_selection"]


def test_missing_selected_artifacts_are_reported_without_touching_study(tmp_path: Path) -> None:
    source = Path(__file__).resolve().parents[2] / "results" / "final_30_paired_seed_v1"
    shutil.copy2(source / "manifest.json", tmp_path / "manifest.json")
    shutil.copy2(source / "final_trials.csv", tmp_path / "final_trials.csv")
    temporary_catalog = TrialCatalog(tmp_path)
    with pytest.raises(ValueError, match="selected trial is incomplete"):
        temporary_catalog.load_trial(("linear", 20, "random", 202801))


@pytest.mark.parametrize("strategy", ["random", "grid", "gpc_uncertainty", "gpc_boundary"])
def test_recorded_candidate_order_replays_exactly_for_all_strategies(
    catalog: TrialCatalog, strategy: str
) -> None:
    trial = catalog.load_trial(("linear", 20, strategy, 202801))
    result = verify_candidate_replay(trial, catalog.manifest)
    assert result["status"] == "EXACT_REPLAY_VERIFIED"
    assert result["verified_candidates"] == len(trial["candidates"]) == 20
    assert "no reference or holdout labels" in result["information_used_for_selection"]


def test_gpc_map_uses_only_the_selected_prefix_and_obeys_the_gate(catalog: TrialCatalog) -> None:
    trial = catalog.load_trial(("linear", 60, "gpc_boundary", 202801))
    unavailable = reconstruct_model_state(trial, catalog.manifest, 0)
    assert unavailable["status"] == "UNAVAILABLE"

    counts: Counter[str] = Counter()
    eligible_count = 0
    first_reliable_prefix = None
    for observation in trial["observations"]:
        if observation["classification"] in {"SAFE", "WARNING", "FAILURE"}:
            counts[observation["classification"]] += 1
            eligible_count += 1
        if eligible_count >= 12 and all(counts[label] >= 2 for label in ("SAFE", "WARNING", "FAILURE")):
            first_reliable_prefix = int(observation["candidate_sequence"])
            break
    assert first_reliable_prefix is not None

    first_state = reconstruct_model_state(trial, catalog.manifest, first_reliable_prefix)
    assert first_state["status"] == "AVAILABLE_RECONSTRUCTED_MODEL_STATE"
    assert max(first_state["training_sequences"]) <= first_reliable_prefix
    assert len(first_state["probabilities"]) == first_state["resolution"]
    assert len(first_state["probabilities"][0]) == first_state["resolution"]
    assert {"holdout_labels", "reference_labels"}.isdisjoint(first_state)

    changed_future = copy.deepcopy(trial)
    future = next(item for item in changed_future["observations"] if item["candidate_sequence"] > first_reliable_prefix)
    future["classification"] = next(label for label in ("SAFE", "WARNING", "FAILURE") if label != future["classification"])
    second_state = reconstruct_model_state(changed_future, catalog.manifest, first_reliable_prefix)
    assert second_state["probabilities"] == first_state["probabilities"]


def test_adaptive_trial_summary_is_attached_to_manual_catalog_payload() -> None:
    catalog = CombinedTrialCatalog()
    selected = catalog.resolve(
        "nonlinear", 40, "rf_uncertainty", 202801, "adaptive_extension_v1"
    )
    trial = catalog.load_trial(selected)
    assert trial["catalog_summary"]["evaluation_attempts"] == 40
    assert trial["metrics"]["common_boundary_error"] is not None
    assert trial["metrics"]["common_transition_discovery"]["both_transitions_discovered"] is True
    assert trial["metrics"]["holdout_metrics"]["macro_f1"] is not None
    assert trial["metrics"]["holdout_metrics"]["balanced_accuracy"] is not None


def test_sobol_combined_main_study_load_regression() -> None:
    catalog = CombinedTrialCatalog()
    selected = catalog.resolve(
        "linear", 20, "sobol", 202801, "combined_main_study"
    )
    trial = catalog.load_trial(selected)
    assert trial["dataset"] == "space_filling_extension_v1"
    assert trial["key"]["strategy"] == "sobol"
    assert len(trial["candidates"]) == 20


def test_all_36_different_algorithm_pairs_load() -> None:
    catalog = CombinedTrialCatalog()
    strategies = [
        "random", "grid", "sobol", "latin_hypercube",
        "gpc_uncertainty", "gpc_boundary", "rf_uncertainty",
        "rf_boundary", "adaptive_boundary_refinement",
    ]
    for first, second in itertools.combinations(strategies, 2):
        first_selected = catalog.resolve(
            "linear", 20, first, 202801, "combined_main_study"
        )
        second_selected = catalog.resolve(
            "linear", 20, second, 202801, "combined_main_study"
        )
        assert catalog.load_trial(first_selected)["key"]["strategy"] == first
        assert catalog.load_trial(second_selected)["key"]["strategy"] == second


def test_all_retained_trials_load_through_combined_catalog() -> None:
    catalog = CombinedTrialCatalog()
    payload = catalog.catalog_payload()
    failed = []
    loaded = 0
    for experiment in payload["experiments"]:
        try:
            dataset = experiment["dataset"]
            selected = catalog.resolve(
                experiment["benchmark"],
                experiment["budget"],
                experiment["strategy"],
                experiment["seed"],
                dataset,
            )
            trial = catalog.load_trial(selected)
            if trial["key"]["strategy"] != experiment["strategy"]:
                failed.append((experiment, "strategy mismatch"))
            else:
                loaded += 1
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            failed.append((experiment, str(exc)))
    assert loaded == 1890
    assert failed == []

