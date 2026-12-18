"""Validate the completed study, reconstruct holdout confusion matrices, and generate figures."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import matplotlib
import numpy
import scipy

from .boundary_plots import plot_boundary_discovery, plot_boundary_error
from .classification_plots import (
    plot_classification_performance,
    plot_confusion_matrices,
)
from .classification_replay import replay_confusions
from .data_loader import DEFAULT_STUDY_ROOT, REPOSITORY_ROOT, load_study
from .efficiency_plots import plot_computational_efficiency, plot_evaluation_efficiency
from .statistical_plots import plot_paired_differences_vs_grid, plot_seed_distributions

DEFAULT_OUTPUT_DIR = REPOSITORY_ROOT / "research" / "red_team_poc" / "visualization" / "outputs"


def study_input_digest(study_root: Path) -> str:
    """Fingerprint the manifest, aggregate tables, trial metrics, and workflows used here."""
    files = [study_root / "manifest.json", study_root / "final_trials.csv", study_root / "final_summary.json"]
    files.extend(study_root.rglob("*-metrics.json"))
    files.extend(study_root.rglob("*-workflow.json"))
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(path.relative_to(study_root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()


def generate(study_dir: Path, output_dir: Path, *, force_replay: bool = False) -> list[Path]:
    study_dir = study_dir.resolve()
    output_dir = output_dir.resolve()
    if output_dir == study_dir or study_dir in output_dir.parents:
        raise ValueError("visualization outputs must stay outside the immutable final-study directory")
    data = load_study(study_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    cache_path = output_dir / "reconstructed_holdout_confusions.json"
    if force_replay and cache_path.exists():
        cache_path.unlink()
    print(f"Validated {len(data.trials)} trials from {study_dir}; study outputs remain read-only.", flush=True)

    def progress(done: int, total: int) -> None:
        print(f"Reconstructed holdout predictions: {done}/{total}", flush=True)

    matrices = replay_confusions(data, cache_path=cache_path, progress=progress)
    generated: list[Path] = []
    generated.extend(plot_boundary_error(data, output_dir, "common_boundary_error"))
    generated.extend(plot_boundary_error(data, output_dir, "native_boundary_error", native=True))
    generated.extend(plot_boundary_discovery(data, output_dir))
    generated.extend(plot_classification_performance(data, output_dir))
    generated.extend(plot_confusion_matrices(matrices, output_dir))
    generated.extend(plot_computational_efficiency(data, output_dir))
    generated.extend(plot_evaluation_efficiency(data, output_dir))
    generated.extend(plot_seed_distributions(data, output_dir))
    generated.extend(plot_paired_differences_vs_grid(data, output_dir))

    versions = {
        "python": ".".join(map(str, sys.version_info[:3])),
        "matplotlib": matplotlib.__version__,
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
    }
    figure_manifest = {
        "study": data.manifest["study"],
        "study_status": data.manifest["study_status"],
        "completed_trials": data.manifest["completed_trials"],
        "input_artifact_sha256": study_input_digest(study_dir),
        "holdout_confusion_predictions": "reconstructed and checked against stored holdout metrics",
        "figure_formats": ["PNG (300 dpi)", "PDF (vector)"],
        "software_versions": versions,
        "figures": [path.name for path in generated],
        "configuration": {
            "holdout_resolution": data.manifest["holdout_resolution"],
            "paired_seeds": data.manifest["seeds"],
            "budgets": data.manifest["budgets"],
            "strategies": data.manifest["strategies"],
            "common_boundary_error_primary": True,
            "native_boundary_error_separate": True,
            "confidence_intervals": "unadjusted exploratory paired 95% t intervals",
        },
    }
    manifest_path = output_dir / "figure_manifest.json"
    manifest_path.write_text(json.dumps(figure_manifest, indent=2) + "\n", encoding="utf-8")
    generated.extend([cache_path, manifest_path])
    print(f"Generated {len(generated) - 2} figure files plus replay cache and figure manifest in {output_dir}", flush=True)
    for path in generated:
        print(path, flush=True)
    return generated


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-dir", type=Path, default=DEFAULT_STUDY_ROOT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--force-replay", action="store_true", help="rebuild reconstructed holdout confusion matrices")
    args = parser.parse_args()
    generate(args.study_dir, args.output_dir, force_replay=args.force_replay)


if __name__ == "__main__":
    main()
