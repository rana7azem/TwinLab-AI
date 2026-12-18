"""Integrity, deterministic replay, and prefix-only model-state checks."""

from __future__ import annotations

import copy
import shutil
from collections import Counter
from pathlib import Path

import pytest

from research.red_team_poc.visualization.src.interactive.catalog import TrialCatalog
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

