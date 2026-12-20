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
        self.is_extension = self.manifest.get("study") == "space_filling_extension_v1"
        if self.is_extension:
            if self.manifest.get("status") != "COMPLETE" or self.manifest.get("completed_trials") != 360:
                raise ValueError("space-filling extension manifest is not a complete 360-trial study")
            if self.manifest.get("strategies") != ["sobol", "latin_hypercube"]:
                raise ValueError("space-filling extension strategy inventory is invalid")
        else:
            validate_manifest(self.manifest)
        with (self.root / "final_trials.csv").open(encoding="utf-8", newline="") as stream:
            self.rows = list(csv.DictReader(stream))
        keys = [trial_key(row) for row in self.rows]
        if self.is_extension:
            expected = {
                (benchmark, budget, strategy, seed)
                for benchmark in BENCHMARKS
                for budget in BUDGETS
                for strategy in ("sobol", "latin_hypercube")
                for seed in SEEDS
            }
            if len(keys) != len(expected) or set(keys) != expected:
                raise ValueError("extension trial inventory is incomplete, duplicated, or unexpected")
        else:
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
            "strategies": list(self.manifest["strategies"]),
            "seeds": list(self.manifest["seeds"]),
            "dataset": self.manifest["study"],
            "experiments": experiments,
        }


    def resolve(self, benchmark: str, budget: int, strategy: str, seed: int) -> tuple[str, int, str, int]:
        key = (benchmark, budget, strategy, seed)
        allowed_strategies = ("sobol", "latin_hypercube") if self.is_extension else STRATEGIES
        if benchmark not in BENCHMARKS or budget not in BUDGETS or strategy not in allowed_strategies or seed not in self.manifest["seeds"]:
            raise ValueError("invalid experiment configuration")
        if key not in self.by_key:
            raise ValueError("the selected experiment is not present in the completed study")
        return key

    def load_trial(self, key: tuple[str, int, str, int]) -> dict[str, Any]:
        if self.is_extension:
            benchmark, budget, strategy, seed = key
            stem = f"{strategy}-seed{seed}"
            directory = self.root / benchmark / f"budget_{budget}"
            paths = {
                "workflow": directory / f"{stem}-workflow.json",
                "metrics": directory / f"{stem}-metrics.json",
                "csv": directory / f"{stem}.csv",
                "svg": directory / f"{stem}.svg",
            }
        else:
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
            "key": {
                "benchmark": key[0], "budget": key[1], "strategy": key[2],
                "seed": key[3], "dataset": self.manifest["study"],
            },
            "dataset": self.manifest["study"],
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
                "study": self.manifest["study"],
                "study_status": self.manifest["study_status"],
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


class CombinedTrialCatalog:
    """Expose both immutable studies while loading only a selected trial."""

    @staticmethod
    def _adaptive_discovery(trial: dict[str, Any]) -> dict[str, Any]:
        estimate = trial.get("boundary_estimate") or {}
        contours = estimate.get("contours") or {}
        safe_warning = bool(contours.get("SAFE_WARNING"))
        warning_failure = bool(contours.get("WARNING_FAILURE"))
        if safe_warning and warning_failure:
            return {"both_transitions_discovered": True}
        if safe_warning or warning_failure:
            return {"both_transitions_discovered": False}
        return {"both_transitions_discovered": None}

    def __init__(self):
        extension_root = (
            REPOSITORY_ROOT / "research" / "red_team_poc" / "results" / "space_filling_extension_v1"
        )
        self.catalogs = {
            "final_30_paired_seed_v1": TrialCatalog(DEFAULT_STUDY_ROOT),
            "space_filling_extension_v1": TrialCatalog(extension_root),
        }
        adaptive_root = (
            REPOSITORY_ROOT / "research" / "red_team_poc" / "results" / "adaptive_extension_v1"
        )
        pilot_root = (
            REPOSITORY_ROOT / "research" / "red_team_poc" / "results" / "adaptive_extension_pilot_v1"
        )
        self.manual_trials: dict[str, dict[tuple[str, int, str, int], dict[str, Any]]] = {}
        self.manual_manifests: dict[str, dict[str, Any]] = {}
        for dataset, root in (("adaptive_extension_v1", adaptive_root), ("adaptive_extension_pilot_v1", pilot_root)):
            manifest_path = root / "manifest.json"
            if not manifest_path.is_file():
                continue
            manifest = read_json(manifest_path)
            trials: dict[tuple[str, int, str, int], dict[str, Any]] = {}
            for path in root.rglob("automated-*.json"):
                trial = read_json(path)
                config = trial.get("config", {})
                benchmark = (
                    "linear"
                    if config.get("benchmark_version") == "synthetic-2d-v1"
                    else "nonlinear"
                )
                key = (benchmark, config.get("budget"), config.get("strategy"), config.get("seed"))
                if all(value is not None for value in key):
                    trials[key] = trial
            self.manual_trials[dataset] = trials
            self.manual_manifests[dataset] = manifest
        self.by_key = {
            (*key, dataset): catalog
            for catalog in self.catalogs.values()
            for dataset in [catalog.manifest["study"]]
            for key in catalog.by_key
        }

    def catalog_payload(self) -> dict[str, Any]:
        datasets = []
        experiments = []
        combined_experiments = []
        for dataset, catalog in self.catalogs.items():
            payload = catalog.catalog_payload()
            datasets.append({
                "id": dataset,
                "study_status": payload["study_status"],
                "completed_trials": payload["completed_trials"],
                "strategies": payload["strategies"],
            })
            experiments.extend({**item, "dataset": dataset} for item in payload["experiments"])
            combined_experiments.extend({**item, "dataset": dataset} for item in payload["experiments"])
        for dataset, trials in self.manual_trials.items():
            manifest = self.manual_manifests[dataset]
            datasets.append({
                "id": dataset,
                "study_status": manifest["study_status"],
                "completed_trials": manifest["completed_trials"],
                "strategies": manifest["strategies"],
            })
            if dataset == "adaptive_extension_v1":
                combined_experiments.extend(
                    {
                        "benchmark": key[0],
                        "budget": key[1],
                        "strategy": key[2],
                        "seed": key[3],
                        "dataset": dataset,
                    }
                    for key in sorted(trials)
                )
            experiments.extend(
                {
                    "benchmark": key[0],
                    "budget": key[1],
                    "strategy": key[2],
                    "seed": key[3],
                    "dataset": dataset,
                }
                for key in sorted(trials)
            )
        datasets.insert(0, {
            "id": "combined_main_study",
            "study_status": "Internal synthetic development study — formal research protocol approval pending.",
            "completed_trials": 1620,
            "strategies": [
                "random", "grid", "sobol", "latin_hypercube",
                "gpc_uncertainty", "gpc_boundary", "rf_uncertainty",
                "rf_boundary", "adaptive_boundary_refinement",
            ],
        })
        experiments = [
            {**item, "logical_dataset": item["dataset"]}
            for item in experiments
        ]
        return {
            "study_status": next(iter(self.catalogs.values())).manifest["study_status"],
            "datasets": datasets,
            "completed_trials": len(experiments),
            "benchmarks": list(BENCHMARKS),
            "budgets": list(BUDGETS),
            "strategies": ["random", "grid", "sobol", "latin_hypercube", "gpc_uncertainty", "gpc_boundary", "rf_uncertainty", "rf_boundary", "adaptive_boundary_refinement"],
            "experiments": experiments,
        }

    def resolve(self, benchmark: str, budget: int, strategy: str, seed: int, dataset: str | None = None):
        if dataset == "combined_main_study":
            source_by_strategy = {
                "random": "final_30_paired_seed_v1",
                "grid": "final_30_paired_seed_v1",
                "gpc_uncertainty": "final_30_paired_seed_v1",
                "gpc_boundary": "final_30_paired_seed_v1",
                "sobol": "space_filling_extension_v1",
                "latin_hypercube": "space_filling_extension_v1",
                "rf_uncertainty": "adaptive_extension_v1",
                "rf_boundary": "adaptive_extension_v1",
                "adaptive_boundary_refinement": "adaptive_extension_v1",
            }
            source = source_by_strategy.get(strategy)
            if source is None:
                raise ValueError("invalid algorithm for Combined Main Study")
            return self.resolve(benchmark, budget, strategy, seed, source)
        for manual_dataset, trials in self.manual_trials.items():
            key = (benchmark, budget, strategy, seed)
            if (dataset is None or dataset == manual_dataset) and key in trials:
                return (*key, manual_dataset)
        candidates = [
            (key, catalog)
            for key, catalog in self.by_key.items()
            if key[:4] == (benchmark, budget, strategy, seed)
            and (dataset is None or key[4] == dataset)
        ]
        if len(candidates) != 1:
            raise ValueError("invalid experiment configuration or unavailable dataset trial")
        return candidates[0][0]

    def load_trial(self, selected):
        if len(selected) == 5 and selected[4] in self.manual_trials:
            dataset = selected[4]
            key = selected[:4]
            trial = self.manual_trials[dataset][key]
            benchmark, budget, strategy, seed = key
            summary_root = (
                REPOSITORY_ROOT
                / "research"
                / "red_team_poc"
                / "results"
                / dataset
                / f"budget_{budget}"
                / "benchmarks"
                / benchmark
                / "benchmark-summary.json"
            )
            recorded = {}
            if summary_root.is_file():
                summary = read_json(summary_root)
                recorded = next(
                    (
                        item for item in summary.get("results", [])
                        if item.get("strategy") == strategy
                        and item.get("seed") == seed
                        and item.get("budget") == budget
                    ),
                    {},
                )
            holdout = recorded.get("holdout_metrics") or {}
            catalog_summary = {
                "evaluation_attempts": recorded.get("consumed", trial.get("budget_consumed")),
                "runtime_total_seconds": None,
            }
            metrics = {
                "common_boundary_error": recorded.get("diagnostic"),
                "native_boundary_error": None,
                "common_transition_discovery": self._adaptive_discovery(
                    trial
                ),
                "holdout_metrics": holdout,
                "convergence_warning_count": None,
            }
            candidates = trial.get("candidates", [])
            observations = trial.get("observations", [])
            benchmark = key[0]
            return {
                "key": {
                    "benchmark": key[0],
                    "budget": key[1],
                    "strategy": key[2],
                    "seed": key[3],
                    "dataset": dataset,
                },
                "dataset": dataset,
                "catalog_summary": catalog_summary,
                "config": trial.get("config", {}),
                "candidates": candidates,
                "observations": observations,
                "transitions": trial.get("transitions", []),
                "native_boundary": trial.get("boundary_estimate"),
                "common_boundary": trial.get("boundary_estimate"),
                "metrics": metrics,
                "workflow_summary": {
                    "termination_reason": trial.get("termination_reason"),
                    "budget_consumed": trial.get("budget_consumed"),
                    "session_id": trial.get("session_id"),
                },
                "reference": _reference_payload(benchmark),
                "provenance": {
                    "study": dataset,
                    "study_status": self.manual_manifests[dataset]["study_status"],
                    "recorded_candidates": "Frozen workflow JSON",
                    "recorded_labels": "Frozen workflow observations",
                    "reference_geometry": "Independent synthetic reference; display only",
                    "model_predictions": "Recorded/verified replay only",
                },
            }
        catalog = self.by_key[selected]
        key = selected[:4]
        trial = catalog.load_trial(key)
        trial["dataset"] = catalog.manifest["study"]
        return trial

    def manifest_for(self, selected):
        if len(selected) == 5 and selected[4] in self.manual_manifests:
            return self.manual_manifests[selected[4]]
        return self.by_key[selected].manifest

