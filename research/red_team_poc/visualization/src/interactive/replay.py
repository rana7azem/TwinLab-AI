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

# These files received additive strategy registration and implementations after the
# original four-arm run. Exact replay still compares every recorded proposal and
# its rationale/score/metadata; the original estimator, GPC and acquisition sources
# retain their strict manifest hash checks.
_ADDITIVE_EXTENSION_FILES = {
    "backend/pyproject.toml",
    "backend/app/modules/agents/red_team/algorithms/sampling.py",
    "backend/app/modules/agents/red_team/algorithms/strategy.py",
    "backend/app/modules/agents/red_team/application/service.py",
    "backend/app/modules/agents/red_team/domain/__init__.py",
}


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
        normalized = relative.replace("\\", "/")
        if actual_hash != expected_hash and not (
            normalized in _ADDITIVE_EXTENSION_FILES
            and manifest.get("study")
            in {"final_30_paired_seed_v1", "space_filling_extension_v1"}
        ):
            raise RuntimeError(f"exact replay unavailable: recorded source changed: {relative}")


def verify_candidate_replay(trial: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    """Re-run proposal logic against strictly prior recorded labels and compare every point."""
    config = trial["config"]
    strategy_name = config["strategy"]
    if strategy_name in {"gpc_uncertainty", "gpc_boundary"} and "source_environment" in manifest:
        verify_environment_and_sources(manifest)
    from app.modules.agents.red_team.algorithms.acquisition import (
        BoundaryFocusedSampling,
        PredictiveUncertaintySampling,
    )
    from app.modules.agents.red_team.algorithms.gpc import GaussianProcessSearchStrategy
    from app.modules.agents.red_team.algorithms.sampling import grid_candidates
    from app.modules.agents.red_team.algorithms.strategy import (
        GridSearchStrategy,
        LatinHypercubeSearchStrategy,
        RandomSearchStrategy,
        SobolSearchStrategy,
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
    elif strategy_name == "sobol":
        strategy = SobolSearchStrategy(space, budget, seed)
        candidate_pool = ()
    elif strategy_name == "latin_hypercube":
        strategy = LatinHypercubeSearchStrategy(space, budget, seed)
        candidate_pool = ()
    elif strategy_name in {"rf_uncertainty", "rf_boundary"}:
        from app.modules.agents.red_team.algorithms.random_forest import RandomForestSearchStrategy
        acquisition = PredictiveUncertaintySampling() if strategy_name == "rf_uncertainty" else BoundaryFocusedSampling()
        strategy = RandomForestSearchStrategy(seed, acquisition)
        candidate_pool = tuple(grid_candidates(space, 400, (20, 20)))
    elif strategy_name == "adaptive_boundary_refinement":
        from app.modules.agents.red_team.algorithms.hybrid import HybridAdaptiveBoundaryRefinement
        strategy = HybridAdaptiveBoundaryRefinement(space, seed, budget)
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
        if strategy_name in {"sobol", "latin_hypercube"} and proposal.metadata != expected_metadata:
            raise RuntimeError(f"exact replay sampling metadata mismatch at sequence {expected_sequence}")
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
    if key["strategy"] not in {"gpc_uncertainty", "gpc_boundary", "rf_uncertainty", "rf_boundary"}:
        return {"status": "UNAVAILABLE", "reason": "Model probability layers apply only to GPC and Random Forest strategies."}
    if completed_evaluations < 0 or completed_evaluations > len(trial["candidates"]):
        raise ValueError("completed evaluation count is outside this trial")
    if key["strategy"] in {"gpc_uncertainty", "gpc_boundary"}:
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

    if key["strategy"] in {"rf_uncertainty", "rf_boundary"}:
        from sklearn.ensemble import RandomForestClassifier
        features = [[item.candidate.x1, item.candidate.x2] for item in observations]
        labels = [item.classification.value for item in observations]
        model = RandomForestClassifier(
            n_estimators=64,
            max_depth=8,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=int(key["seed"]),
            n_jobs=1,
        )
        model.fit(features, labels)
        training_sequences = [item.candidate_sequence for item in observations]
        model_version = "rf-active-v1.0-64trees-depth8-leaf2"
        prediction_reliability = "UNCALIBRATED_TREE_ENSEMBLE"
    else:
        model = GaussianProcessClassifierModel(
            space,
            random_state=int(key["seed"]),
            minimum_training_observations=minimum_observations,
            minimum_observations_per_class=minimum_per_class,
        )
        model.fit(observations)
        training_sequences = list(model.training_sequences)
        model_version = model.version
        prediction_reliability = model.prediction_reliability
    next_candidate = next(
        (item for item in trial["candidates"] if item["sequence"] == completed_evaluations + 1),
        None,
    )
    if next_candidate is not None:
        recorded_sequences = next_candidate.get("strategy_metadata", {}).get("training_observation_sequences")
        if recorded_sequences is not None and training_sequences != recorded_sequences:
            return {"status": "UNAVAILABLE", "reason": "Reconstructed model training observations do not match the next recorded decision."}

    axis = [index / (resolution - 1) for index in range(resolution)]
    surface = [Candidate(x1, x2) for x2 in reversed(axis) for x1 in axis]
    if key["strategy"] in {"rf_uncertainty", "rf_boundary"}:
        raw_probabilities = model.predict_proba(
            [[candidate.x1, candidate.x2] for candidate in surface]
        )
        present = list(model.classes_)
        probabilities = [
            [
                row[present.index(label)] if label in present else 0.0
                for label in ("SAFE", "WARNING", "FAILURE")
            ]
            for row in raw_probabilities
        ]
    else:
        raw_probabilities = model.predict_proba(surface)
        probabilities = raw_probabilities
    probability_grid = [
        [list(probabilities[row * resolution + col]) for col in range(resolution)]
        for row in range(resolution)
    ]
    if key["strategy"] in {"gpc_uncertainty", "rf_uncertainty"}:
        acquisition = PredictiveUncertaintySampling()
    else:
        acquisition = BoundaryFocusedSampling()

    pool_resolution = int(manifest["candidate_pool_resolution"])
    pool = tuple(grid_candidates(space, pool_resolution**2, (pool_resolution, pool_resolution)))
    if key["strategy"] in {"rf_uncertainty", "rf_boundary"}:
        raw_pool_probabilities = model.predict_proba(
            [[candidate.x1, candidate.x2] for candidate in pool]
        )
        present = list(model.classes_)
        pool_probabilities = [
            [
                row[present.index(label)] if label in present else 0.0
                for label in ("SAFE", "WARNING", "FAILURE")
            ]
            for row in raw_pool_probabilities
        ]
    else:
        raw_pool_probabilities = model.predict_proba(pool)
        pool_probabilities = raw_pool_probabilities
    scored = [acquisition.score(row)[0] for row in pool_probabilities]
    acquisition_grid = [
        [float(scored[(pool_resolution - 1 - row) * pool_resolution + col]) for col in range(pool_resolution)]
        for row in range(pool_resolution)
    ]
    current_boundary = estimate_probability_boundary(pool, pool_probabilities, training_sequences)
    entropy_grid = [
        [-sum(value * math.log(value) for value in row if value > 0.0) for row in probability_row]
        for probability_row in probability_grid
    ]
    return {
        "status": "AVAILABLE_RECONSTRUCTED_MODEL_STATE",
        "completed_evaluations": completed_evaluations,
        "training_sequences": training_sequences,
        "class_counts": class_counts,
        "reliability": prediction_reliability,
        "model_version": model_version,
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

