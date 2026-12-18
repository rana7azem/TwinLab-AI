"""On-demand access to the frozen study catalog and one selected trial."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

from ..data_loader import DEFAULT_STUDY_ROOT, REPOSITORY_ROOT
from ..validation import (
    BENCHMARKS,
    BUDGETS,
    SEEDS,
    STRATEGIES,
    expected_artifact_paths,
    expected_trial_keys,
    trial_key,
    validate_manifest,
    validate_trial_inventory,
)

VISUALIZATION_ROOT = Path(__file__).resolve().parents[2]
APP_ROOT = VISUALIZATION_ROOT / "app"
BACKEND_ROOT = REPOSITORY_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"could not read valid JSON from {path.name}") from exc
    if not isinstance(value, dict):
        raise TypeError(f"expected a JSON object in {path.name}")
    return value


class TrialCatalog:
    """Read the small summary table at startup and detailed files only on selection."""

    def __init__(self, study_root: Path = DEFAULT_STUDY_ROOT):
        self.root = study_root.resolve()
        self.manifest = read_json(self.root / "manifest.json")
        validate_manifest(self.manifest)
        with (self.root / "final_trials.csv").open(encoding="utf-8", newline="") as stream:
            self.rows = list(csv.DictReader(stream))
        keys = [trial_key(row) for row in self.rows]
        validate_trial_inventory(keys, expected_trial_keys())
        self.by_key = {trial_key(row): row for row in self.rows}

    def catalog_payload(self) -> dict[str, Any]:
        fields = (
            "benchmark", "budget", "strategy", "seed", "evaluation_attempts",
            "completed_executions", "common_boundary_error", "native_boundary_error",
            "macro_f1", "balanced_accuracy", "runtime_total_seconds",
        )
        experiments = []
        for row in self.rows:
            item: dict[str, Any] = {}
            for name in fields:
                value = row.get(name)
                if value in (None, ""):
                    item[name] = None
                elif name in {"budget", "seed", "evaluation_attempts", "completed_executions"}:
                    item[name] = int(value)
                else:
                    item[name] = value if name in {"benchmark", "strategy"} else float(value)
            experiments.append(item)
        return {
            "study": self.manifest["study"],
            "study_status": self.manifest["study_status"],
            "completed_trials": self.manifest["completed_trials"],
            "benchmarks": list(BENCHMARKS),
            "budgets": list(BUDGETS),
            "strategies": list(STRATEGIES),
            "seeds": list(SEEDS),
            "experiments": experiments,
        }

    def resolve(self, benchmark: str, budget: int, strategy: str, seed: int) -> tuple[str, int, str, int]:
        key = (benchmark, budget, strategy, seed)
        if benchmark not in BENCHMARKS or budget not in BUDGETS or strategy not in STRATEGIES or seed not in SEEDS:
            raise ValueError("invalid experiment configuration")
        if key not in self.by_key:
            raise ValueError("the selected experiment is not present in the completed study")
        return key

    def load_trial(self, key: tuple[str, int, str, int]) -> dict[str, Any]:
        paths = expected_artifact_paths(self.root, key)
        missing = [name for name, path in paths.items() if not path.is_file()]
        if missing:
            raise ValueError(f"selected trial is incomplete; missing {', '.join(missing)} artifact(s)")
        workflow = read_json(paths["workflow"])
        metrics = read_json(paths["metrics"])
        if trial_key(metrics) != key:
            raise ValueError("selected metrics artifact identity does not match its catalog entry")
        config = workflow.get("config", {})
        expected_benchmark_version = "synthetic-2d-v1" if key[0] == "linear" else "synthetic-nonlinear-2d-v1"
        if (
            config.get("strategy") != key[2]
            or config.get("budget") != key[1]
            or config.get("seed") != key[3]
            or config.get("benchmark_version") != expected_benchmark_version
        ):
            raise ValueError("selected workflow identity does not match its catalog entry")
        candidates = sorted(workflow.get("candidates", []), key=lambda item: item.get("sequence", -1))
        observations = sorted(workflow.get("observations", []), key=lambda item: item.get("candidate_sequence", -1))
        if len({item.get("sequence") for item in candidates}) != len(candidates):
            raise ValueError("selected workflow contains duplicate candidate sequence numbers")
        observation_sequences = {item.get("candidate_sequence") for item in observations}
        if not observation_sequences.issubset({item["sequence"] for item in candidates}):
            raise ValueError("selected workflow contains observations without candidates")
        reference = _reference_payload(key[0])
        summary_row = self.by_key[key]
        return {
            "key": {"benchmark": key[0], "budget": key[1], "strategy": key[2], "seed": key[3]},
            "catalog_summary": _convert_row(summary_row),
            "config": config,
            "candidates": candidates,
            "observations": observations,
            "transitions": workflow.get("transitions", []),
            "native_boundary": metrics.get("native_boundary_estimate"),
            "common_boundary": metrics.get("common_boundary_estimate"),
            "metrics": metrics,
            "workflow_summary": {
                "termination_reason": workflow.get("termination_reason"),
                "budget_consumed": workflow.get("budget_consumed"),
                "session_id": workflow.get("session_id"),
            },
            "reference": reference,
            "provenance": {
                "recorded_candidates": "Frozen workflow JSON",
                "recorded_labels": "Frozen workflow observations",
                "reference_geometry": "Independent synthetic reference; display only",
                "model_predictions": "Reconstructed from prior recorded observations only",
            },
        }


def _convert_row(row: dict[str, str]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, value in row.items():
        if value in (None, ""):
            result[name] = None
        elif name in {"budget", "seed", "evaluation_attempts", "completed_executions"}:
            result[name] = int(value)
        elif name in {"benchmark", "strategy"}:
            result[name] = value
        else:
            try:
                result[name] = float(value)
            except ValueError:
                result[name] = value
    return result


def _reference_payload(benchmark: str, resolution: int = 61) -> dict[str, Any]:
    """Prepare reference-only labels and contours for display, never for model fitting."""
    from app.modules.agents.red_team.domain import Candidate
    from app.modules.agents.red_team.infrastructure.synthetic.reference import (
        reference_for,
    )

    version = "synthetic-2d-v1" if benchmark == "linear" else "synthetic-nonlinear-2d-v1"
    reference = reference_for(version)
    # Image rows run from top to bottom; reverse x2 so larger values appear at the top.
    raster = [
        [reference.classify(Candidate(x / (resolution - 1), y / (resolution - 1))).value for x in range(resolution)]
        for y in reversed(range(resolution))
    ]
    boundaries = {name: [list(point) for point in points] for name, points in reference.boundary().items()}
    return {"resolution": resolution, "classes": raster, "boundaries": boundaries}

