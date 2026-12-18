"""Reconstruct holdout predictions from frozen trial observations for confusion plots."""

from __future__ import annotations

import hashlib
import json
import sys
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from .data_loader import REPOSITORY_ROOT, StudyData
from .plot_style import CLASS_ORDER
from .validation import BENCHMARKS, BUDGETS, SEEDS, STRATEGIES


def _ensure_project_imports() -> None:
    for path in (REPOSITORY_ROOT / "backend", REPOSITORY_ROOT / "research" / "red_team_poc"):
        value = str(path)
        if value not in sys.path:
            sys.path.insert(0, value)


def _replay_input_digest(data: StudyData) -> str:
    digest = hashlib.sha256()
    for key in sorted(data.workflows_by_key):
        cell = data.root.joinpath(key[0], f"budget_{key[1]}")
        for path in (
            cell / f"{key[2]}-seed{key[3]}-workflow.json",
            cell / f"{key[2]}-seed{key[3]}-metrics.json",
        ):
            digest.update(path.relative_to(data.root).as_posix().encode("utf-8"))
            digest.update(b"\0")
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            digest.update(b"\0")
    return digest.hexdigest()


def _expected_cache_meta(data: StudyData, workflow_digest: str) -> dict[str, Any]:
    resolution = data.manifest["holdout_resolution"]
    resolution = [resolution, resolution] if isinstance(resolution, int) else list(resolution)
    return {
        "study": data.manifest["study"],
        "study_status": data.manifest["study_status"],
        "workflow_artifacts_sha256": workflow_digest,
        "holdout_resolution": resolution,
        "class_order": list(CLASS_ORDER),
        "reconstruction": "per-trial GPC replay on frozen synthetic reference holdout",
        "recorded_source_sha256": data.manifest["source_environment"]["source_sha256"],
        "recorded_libraries": {
            name: data.manifest["source_environment"][name]
            for name in ("python", "numpy", "scipy", "scikit_learn")
        },
    }


def _cache_to_matrices(cache: dict[str, Any]) -> dict[tuple[str, int, str], np.ndarray]:
    return {
        (item["benchmark"], int(item["budget"]), item["strategy"]): np.asarray(item["counts"], dtype=np.int64)
        for item in cache["matrices"]
    }


def _read_cache(path: Path, meta: dict[str, Any]) -> dict[tuple[str, int, str], np.ndarray] | None:
    if not path.is_file():
        return None
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if cache.get("metadata") != meta:
        return None
    try:
        matrices = _cache_to_matrices(cache)
    except (KeyError, TypeError, ValueError):
        return None
    expected_keys = {(b, n, s) for b in BENCHMARKS for n in BUDGETS for s in STRATEGIES}
    if (
        cache.get("trials_replayed") != 720
        or set(matrices) != expected_keys
        or any(matrix.shape != (3, 3) for matrix in matrices.values())
    ):
        return None
    n_seeds = len(SEEDS)
    if any(int(matrix.sum()) != n_seeds * int(np.prod(meta["holdout_resolution"])) for matrix in matrices.values()):
        return None
    return matrices


def replay_confusions(
    data: StudyData,
    *,
    cache_path: Path,
    progress: Callable[[int, int], None] | None = None,
) -> dict[tuple[str, int, str], np.ndarray]:
    """Replay each recorded GPC holdout fit and verify its saved summary metrics.

    Predictions are reconstructed; no search proposal or synthetic study trial is rerun.
    The model, class order, seed, and holdout resolution come from the frozen study files.
    """
    replay_input_digest = _replay_input_digest(data)
    meta = _expected_cache_meta(data, replay_input_digest)
    cached = _read_cache(cache_path, meta)
    if cached is not None:
        return cached

    _ensure_project_imports()
    import numpy as np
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

    recorded_environment = data.manifest["source_environment"]
    actual_environment = {
        "python": ".".join(str(sys.version_info[index]) for index in range(3)),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
    }
    for name, current in actual_environment.items():
        if recorded_environment.get(name) != current:
            raise RuntimeError(f"cannot reconstruct saved holdout predictions: {name} {current} != {recorded_environment.get(name)}")
    for relative, expected_hash in recorded_environment.get("source_sha256", {}).items():
        if relative.endswith(("gpc_model.py", "holdout.py", "reference.py")):
            source = REPOSITORY_ROOT / Path(relative.replace("\\", "/"))
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            if digest != expected_hash:
                raise RuntimeError(f"cannot reconstruct saved holdout predictions: source changed: {relative}")

    matrices: dict[tuple[str, int, str], np.ndarray] = {
        (benchmark, budget, strategy): np.zeros((3, 3), dtype=np.int64)
        for benchmark in BENCHMARKS
        for budget in BUDGETS
        for strategy in STRATEGIES
    }
    total = len(data.trials)
    for index, trial in enumerate(data.trials, start=1):
        key = (trial["benchmark"], trial["budget"], trial["strategy"], trial["seed"])
        metrics = data.metrics_by_key[key]
        model_config = metrics.get("model_configuration", {})
        if model_config.get("library") != "scikit-learn" or model_config.get("library_version") != sklearn.__version__:
            raise RuntimeError(
                f"cannot exactly replay {key}: recorded scikit-learn {model_config.get('library_version')} "
                f"but installed version is {sklearn.__version__}"
            )
        if model_config.get("random_state") != trial["seed"]:
            raise ValueError(f"recorded classifier random_state does not match seed for {key}")
        if model_config.get("class_order") != list(CLASS_ORDER):
            raise ValueError(f"recorded classifier class order does not match for {key}")
        workflow = data.workflows_by_key[key]
        config = workflow["config"]
        space_data = config["space"]
        space = ParameterSpace(
            tuple(space_data["x1_bounds"]), tuple(space_data["x2_bounds"]), space_data["version"]
        )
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
        sequence = [item.candidate_sequence for item in observations if item.classification in {Classification.SAFE, Classification.WARNING, Classification.FAILURE}]
        if sequence != model_config.get("training_observation_sequences"):
            raise ValueError(f"recorded training observations do not match workflow observations for {key}")
        classifier = GaussianProcessClassifierModel(space, random_state=trial["seed"])
        if classifier.version != model_config.get("model_version"):
            raise RuntimeError(f"recorded GPC model version does not match current wrapper for {key}")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            classifier.fit(observations)
            counts = {label.value: classifier.class_counts[label] for label in classifier.class_counts}
            if counts != model_config.get("training_class_counts"):
                raise ValueError(f"recorded training class counts do not match workflow for {key}")
            holdout = build_reference_holdout(
                config["benchmark_version"],
                space,
                tuple(meta["holdout_resolution"]),
            )
            probabilities = classifier.predict_proba(holdout.points)
        replayed = classification_metrics(holdout, probabilities)
        recorded = metrics.get("holdout_metrics", {})
        if (
            replayed.get("provenance") != recorded.get("provenance")
            or replayed.get("benchmark_version") != recorded.get("benchmark_version")
            or replayed.get("holdout_resolution") != recorded.get("holdout_resolution")
            or replayed.get("sample_count") != recorded.get("sample_count")
        ):
            raise ValueError(f"holdout provenance mismatch for {key}")
        for field in ("macro_f1", "balanced_accuracy", "log_loss", "multiclass_brier_score"):
            if not np.isclose(replayed[field], recorded[field], rtol=1e-10, atol=1e-12):
                raise ValueError(f"replayed {field} mismatch for {key}: {replayed[field]} != {recorded[field]}")
        for label, recall in replayed["per_class_recall"].items():
            if not np.isclose(recall, recorded["per_class_recall"][label], rtol=1e-10, atol=1e-12):
                raise ValueError(f"replayed {label} recall mismatch for {key}")
        matrix = matrices[(trial["benchmark"], trial["budget"], trial["strategy"])]
        actual = np.asarray([item.value for item in holdout.labels])
        predicted = np.asarray([CLASS_ORDER[index] for index in np.argmax(probabilities, axis=1)])
        for actual_index, actual_label in enumerate(CLASS_ORDER):
            for predicted_index, predicted_label in enumerate(CLASS_ORDER):
                matrix[actual_index, predicted_index] += int(np.sum((actual == actual_label) & (predicted == predicted_label)))
        if progress and (index % 30 == 0 or index == total):
            progress(index, total)

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = {
        "metadata": meta,
        "trials_replayed": total,
        "matrices": [
            {
                "benchmark": benchmark,
                "budget": budget,
                "strategy": strategy,
                "n_seed_fits": len(SEEDS),
                "holdout_samples_per_fit": int(np.prod(meta["holdout_resolution"])),
                "counts": matrices[(benchmark, budget, strategy)].tolist(),
            }
            for benchmark in BENCHMARKS
            for budget in BUDGETS
            for strategy in STRATEGIES
        ],
    }
    cache_path.write_text(json.dumps(cache, indent=2) + "\n", encoding="utf-8")
    return matrices
