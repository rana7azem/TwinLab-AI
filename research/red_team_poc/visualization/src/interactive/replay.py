"""Verified candidate replay and on-demand GPC state reconstruction."""

from __future__ import annotations

import hashlib
import math
import sys
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from ..data_loader import REPOSITORY_ROOT

BACKEND_ROOT = REPOSITORY_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


def verify_environment_and_sources(manifest: dict[str, Any]) -> None:
    """Require the exact recorded Python, model libraries, and source files for replay."""
    import scipy
    import sklearn

    expected = manifest["source_environment"]
    actual = {
        "python": ".".join(map(str, sys.version_info[:3])),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
    }
    for name, value in actual.items():
        if expected.get(name) != value:
            raise RuntimeError(f"exact replay unavailable: {name} {value} does not match recorded {expected.get(name)}")
    for relative, expected_hash in expected.get("source_sha256", {}).items():
        source = REPOSITORY_ROOT / Path(relative.replace("\\", "/"))
        if not source.is_file():
            raise RuntimeError(f"exact replay unavailable: recorded source is missing: {relative}")
        actual_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        if actual_hash != expected_hash:
            raise RuntimeError(f"exact replay unavailable: recorded source changed: {relative}")


def verify_candidate_replay(trial: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    """Re-run proposal logic against strictly prior recorded labels and compare every point."""
    verify_environment_and_sources(manifest)
    from app.modules.agents.red_team.algorithms.acquisition import (
        BoundaryFocusedSampling,
        PredictiveUncertaintySampling,
    )
    from app.modules.agents.red_team.algorithms.gpc import GaussianProcessSearchStrategy
    from app.modules.agents.red_team.algorithms.sampling import grid_candidates
    from app.modules.agents.red_team.algorithms.strategy import (
        GridSearchStrategy,
        RandomSearchStrategy,
    )
    from app.modules.agents.red_team.domain import (
        Candidate,
        Classification,
        Observation,
        ParameterSpace,
    )
    from sklearn.exceptions import ConvergenceWarning

    config = trial["config"]
    space_config = config["space"]
    space = ParameterSpace(
        tuple(space_config["x1_bounds"]),
        tuple(space_config["x2_bounds"]),
        space_config["version"],
    )
    strategy_name = config["strategy"]
    seed = int(config["seed"])
    budget = int(config["budget"])
    if strategy_name == "random":
        strategy = RandomSearchStrategy(space, seed)
        candidate_pool: Sequence[Candidate] = ()
    elif strategy_name == "grid":
        strategy = GridSearchStrategy(space, budget, config.get("grid_resolution"))
        candidate_pool = ()
    else:
        resolution = int(manifest["candidate_pool_resolution"])
        candidate_pool = tuple(grid_candidates(space, resolution**2, (resolution, resolution)))
        acquisition = PredictiveUncertaintySampling() if strategy_name == "gpc_uncertainty" else BoundaryFocusedSampling()
        strategy = GaussianProcessSearchStrategy(space, seed, acquisition)

    if config.get("strategy_version") != strategy.version:
        raise RuntimeError("exact replay unavailable: strategy version differs from the recorded workflow")
    observations_by_sequence = {
        int(item["candidate_sequence"]): Observation(
            candidate_sequence=int(item["candidate_sequence"]),
            candidate=Candidate(float(item["candidate"]["x1"]), float(item["candidate"]["x2"])),
            classification=Classification(item["classification"]),
            evaluator_version=str(item["evaluator_version"]),
            provenance=str(item.get("provenance", "SYNTHETIC")),
        )
        for item in trial["observations"]
    }
    ordered_observations: list[Observation] = []
    recorded_candidates = trial["candidates"]
    for expected_sequence, recorded in enumerate(recorded_candidates, start=1):
        if recorded.get("sequence") != expected_sequence:
            raise RuntimeError(f"exact replay unavailable: candidate order breaks at sequence {expected_sequence}")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            proposal = strategy.propose(ordered_observations, candidate_pool)
        if proposal is None:
            raise RuntimeError(f"exact replay unavailable: strategy stopped before candidate {expected_sequence}")
        point = recorded.get("candidate", {})
        if not (
            math.isclose(proposal.candidate.x1, float(point.get("x1", math.nan)), rel_tol=0.0, abs_tol=1e-12)
            and math.isclose(proposal.candidate.x2, float(point.get("x2", math.nan)), rel_tol=0.0, abs_tol=1e-12)
        ):
            raise RuntimeError(f"exact replay candidate mismatch at sequence {expected_sequence}")
        if proposal.rationale != recorded.get("selection_rationale"):
            raise RuntimeError(f"exact replay selection rationale mismatch at sequence {expected_sequence}")
        recorded_score = recorded.get("selection_score")
        if proposal.score is None:
            if recorded_score is not None:
                raise RuntimeError(f"exact replay selection score mismatch at sequence {expected_sequence}")
        elif recorded_score is None or not math.isclose(proposal.score, float(recorded_score), rel_tol=1e-10, abs_tol=1e-12):
            raise RuntimeError(f"exact replay selection score mismatch at sequence {expected_sequence}")
        expected_metadata = recorded.get("strategy_metadata", {})
        for field in (
            "cold_start", "warmup_policy", "warmup_reason", "training_observation_sequences",
            "acquisition", "prediction_status", "prediction_reliability", "class_counts",
            "observed_classes", "model_version", "kernel",
        ):
            if field in proposal.metadata and proposal.metadata[field] != expected_metadata.get(field):
                raise RuntimeError(f"exact replay {field} mismatch at sequence {expected_sequence}")
        observation = observations_by_sequence.get(expected_sequence)
        if observation is not None:
            ordered_observations.append(observation)
    if len(ordered_observations) != len(trial["observations"]):
        raise RuntimeError("exact replay unavailable: an observation was not visited in candidate sequence")
    return {
        "status": "EXACT_REPLAY_VERIFIED",
        "verified_candidates": len(recorded_candidates),
        "strategy_version": strategy.version,
        "information_used_for_selection": "Recorded observations strictly before each candidate; no reference or holdout labels",
    }


def reconstruct_model_state(
    trial: dict[str, Any],
    manifest: dict[str, Any],
    completed_evaluations: int,
    *,
    resolution: int = 41,
) -> dict[str, Any]:
    """Fit one requested GPC state from prior workflow observations only."""
    from app.modules.agents.red_team.algorithms.acquisition import (
        BoundaryFocusedSampling,
        PredictiveUncertaintySampling,
    )
    from app.modules.agents.red_team.algorithms.gpc_model import (
        GaussianProcessClassifierModel,
    )
    from app.modules.agents.red_team.algorithms.sampling import grid_candidates
    from app.modules.agents.red_team.application.estimation import (
        estimate_probability_boundary,
    )
    from app.modules.agents.red_team.domain import (
        Candidate,
        Classification,
        Observation,
        ParameterSpace,
    )

    key = trial["key"]
    if key["strategy"] not in {"gpc_uncertainty", "gpc_boundary"}:
        return {"status": "UNAVAILABLE", "reason": "Model probability layers apply only to GPC strategies."}
    if completed_evaluations < 0 or completed_evaluations > len(trial["candidates"]):
        raise ValueError("completed evaluation count is outside this trial")
    expected_model_version = f"sklearn-gpc-ovr-rbf-v1+sklearn-{manifest['source_environment']['scikit_learn']}"
    if trial["metrics"].get("model_configuration", {}).get("model_version") != expected_model_version:
        return {"status": "UNAVAILABLE", "reason": "Recorded GPC configuration does not match the frozen study metadata."}
    workflow_config = trial["config"]
    space_config = workflow_config["space"]
    space = ParameterSpace(
        tuple(space_config["x1_bounds"]), tuple(space_config["x2_bounds"]), space_config["version"]
    )
    observations = [
        Observation(
            candidate_sequence=int(item["candidate_sequence"]),
            candidate=Candidate(float(item["candidate"]["x1"]), float(item["candidate"]["x2"])),
            classification=Classification(item["classification"]),
            evaluator_version=str(item["evaluator_version"]),
            provenance=str(item.get("provenance", "SYNTHETIC")),
        )
        for item in trial["observations"]
        if int(item["candidate_sequence"]) <= completed_evaluations
    ]
    class_counts = {label.value: sum(item.classification == label for item in observations) for label in Classification if label != Classification.NOT_EVALUABLE}
    minimum_observations = 12
    minimum_per_class = 2
    missing = [label for label in ("SAFE", "WARNING", "FAILURE") if class_counts[label] == 0]
    if len(observations) < minimum_observations or min(class_counts.values()) < minimum_per_class:
        reason = (
            f"GPC reliability gate not met: {len(observations)}/{minimum_observations} observations; "
            f"class counts SAFE/WARNING/FAILURE = {class_counts['SAFE']}/{class_counts['WARNING']}/{class_counts['FAILURE']}"
        )
        return {"status": "UNAVAILABLE", "reason": reason, "class_counts": class_counts}
    if missing:
        return {"status": "UNAVAILABLE", "reason": f"Missing training classes: {', '.join(missing)}", "class_counts": class_counts}

    model = GaussianProcessClassifierModel(
        space,
        random_state=int(key["seed"]),
        minimum_training_observations=minimum_observations,
        minimum_observations_per_class=minimum_per_class,
    )
    model.fit(observations)
    next_candidate = next(
        (item for item in trial["candidates"] if item["sequence"] == completed_evaluations + 1),
        None,
    )
    if next_candidate is not None:
        recorded_sequences = next_candidate.get("strategy_metadata", {}).get("training_observation_sequences")
        if recorded_sequences is not None and list(model.training_sequences) != recorded_sequences:
            return {"status": "UNAVAILABLE", "reason": "Reconstructed model training observations do not match the next recorded decision."}

    axis = [index / (resolution - 1) for index in range(resolution)]
    surface = [Candidate(x1, x2) for x2 in reversed(axis) for x1 in axis]
    probabilities = model.predict_proba(surface)
    probability_grid = [
        [list(probabilities[row * resolution + col]) for col in range(resolution)]
        for row in range(resolution)
    ]
    if key["strategy"] == "gpc_uncertainty":
        acquisition = PredictiveUncertaintySampling()
    else:
        acquisition = BoundaryFocusedSampling()

    pool_resolution = int(manifest["candidate_pool_resolution"])
    pool = tuple(grid_candidates(space, pool_resolution**2, (pool_resolution, pool_resolution)))
    pool_probabilities = model.predict_proba(pool)
    scored = [acquisition.score(row)[0] for row in pool_probabilities]
    acquisition_grid = [
        [float(scored[(pool_resolution - 1 - row) * pool_resolution + col]) for col in range(pool_resolution)]
        for row in range(pool_resolution)
    ]
    current_boundary = estimate_probability_boundary(pool, pool_probabilities, model.training_sequences)
    entropy_grid = [
        [-sum(value * math.log(value) for value in row if value > 0.0) for row in probability_row]
        for probability_row in probability_grid
    ]
    return {
        "status": "AVAILABLE_RECONSTRUCTED_MODEL_STATE",
        "completed_evaluations": completed_evaluations,
        "training_sequences": list(model.training_sequences),
        "class_counts": class_counts,
        "reliability": model.prediction_reliability,
        "model_version": model.version,
        "class_order": ["SAFE", "WARNING", "FAILURE"],
        "resolution": resolution,
        "probabilities": probability_grid,
        "entropy": entropy_grid,
        "acquisition_name": acquisition.name,
        "acquisition_grid": acquisition_grid,
        "acquisition_resolution": pool_resolution,
        "current_boundary": current_boundary.to_dict(),
        "provenance": "Reconstructed from the first completed_evaluations recorded observations; no reference or holdout labels were used for fitting or acquisition.",
    }

