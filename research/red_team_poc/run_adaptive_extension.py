from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
from pathlib import Path

import numpy
import scipy
import sklearn

ROOT = Path(__file__).resolve().parents[2]
STRATEGIES = (
    "rf_uncertainty",
    "rf_boundary",
    "adaptive_boundary_refinement",
)
BENCHMARKS = ("linear", "nonlinear")
BUDGETS = (20, 40, 60)
SEEDS = tuple(range(202801, 202831))
FINAL_ROOT = ROOT / "research" / "red_team_poc" / "results" / "adaptive_extension_v1"
STAGING_ROOT = ROOT / "research" / "red_team_poc" / "results" / ".adaptive_extension_v1_in_progress"

SOURCE_FILES = (
    Path(__file__).resolve(),
    ROOT / "backend" / "app" / "modules" / "agents" / "red_team" / "algorithms" / "random_forest.py",
    ROOT / "backend" / "app" / "modules" / "agents" / "red_team" / "algorithms" / "hybrid.py",
    ROOT / "backend" / "app" / "modules" / "agents" / "red_team" / "application" / "service.py",
    ROOT / "backend" / "app" / "modules" / "agents" / "red_team" / "domain" / "__init__.py",
    ROOT / "research" / "red_team_poc" / "run_study.py",
)


def git_value(*args: str) -> str | None:
    try:
        return subprocess.run(
            ["git", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def directory_fingerprint(root: Path) -> dict[str, object]:
    files = sorted(
        (path for path in root.rglob("*") if path.is_file()),
        key=lambda path: path.relative_to(root).as_posix(),
    )
    digest = hashlib.sha256()
    total_bytes = 0
    for path in files:
        relative = path.relative_to(root).as_posix()
        content = path.read_bytes()
        total_bytes += len(content)
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(str(len(content)).encode("ascii"))
        digest.update(b"\0")
        digest.update(content)
        digest.update(b"\0")
    return {
        "files": len(files),
        "bytes": total_bytes,
        "sha256": digest.hexdigest(),
    }


def source_environment() -> dict[str, object]:
    return {
        "git_revision": git_value("rev-parse", "HEAD"),
        "git_worktree_dirty": bool(git_value("status", "--porcelain")),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
        "source_sha256": {
            str(path.relative_to(ROOT).as_posix()).replace("/", "\\"): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in SOURCE_FILES
            if path.is_file()
        },
    }


def validate(staging: Path) -> list[Path]:
    expected = {
        (benchmark, budget, strategy, seed)
        for benchmark in BENCHMARKS
        for budget in BUDGETS
        for strategy in STRATEGIES
        for seed in SEEDS
    }
    workflow_paths = [
        path
        for path in staging.rglob("automated-*.json")
        if "summary" not in path.name
    ]
    identities: set[tuple[str, int, str, int]] = set()
    for path in workflow_paths:
        workflow = json.loads(path.read_text(encoding="utf-8"))
        config = workflow["config"]
        identity = (
            "linear" if config["benchmark_version"] == "synthetic-2d-v1" else "nonlinear",
            config["budget"],
            config["strategy"],
            config["seed"],
        )
        if identity in identities:
            raise RuntimeError(f"duplicate workflow identity: {identity}")
        identities.add(identity)
        if workflow["budget_consumed"] != config["budget"]:
            raise RuntimeError(f"incorrect budget accounting: {identity}")
    missing = expected - identities
    unexpected = identities - expected
    if missing or unexpected:
        raise RuntimeError(
            f"adaptive trial inventory mismatch: missing={len(missing)}, unexpected={len(unexpected)}"
        )
    for identity in expected:
        benchmark, budget, strategy, seed = identity
        directory = staging / f"budget_{budget}" / "benchmarks" / benchmark
        jsons = list(directory.glob(f"automated-{strategy}-seed{seed}-*.json"))
        csvs = list(directory.glob(f"automated-{strategy}-seed{seed}-*.csv"))
        svgs = list(directory.glob(f"automated-{strategy}-seed{seed}-*.svg"))
        if len(jsons) != 1:
            raise RuntimeError(f"missing workflow JSON: {identity}")
        if len(csvs) != 1:
            raise RuntimeError(f"missing candidate CSV: {identity}")
        if len(svgs) != 1:
            raise RuntimeError(f"missing SVG: {identity}")
    return workflow_paths


def main() -> None:
    parser = argparse.ArgumentParser(description="Run protected 540-trial adaptive extension")
    parser.add_argument("--force-staging", action="store_true")
    args = parser.parse_args()
    if FINAL_ROOT.exists():
        raise RuntimeError(f"refusing to overwrite completed output: {FINAL_ROOT}")
    if STAGING_ROOT.exists():
        if not args.force_staging:
            raise RuntimeError(
                f"in-progress output exists: {STAGING_ROOT}; inspect it or use --force-staging"
            )
        raise RuntimeError("refusing to overwrite existing partial staging directory")
    STAGING_ROOT.mkdir(parents=True)

    python = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"
    seed_text = ",".join(map(str, SEEDS))
    try:
        for benchmark in BENCHMARKS:
            for budget in BUDGETS:
                output = STAGING_ROOT / f"budget_{budget}"
                command = [
                    str(python),
                    str(ROOT / "research" / "red_team_poc" / "run_study.py"),
                    "benchmark",
                    "--strategies",
                    ",".join(STRATEGIES),
                    "--benchmark",
                    benchmark,
                    "--budget",
                    str(budget),
                    "--seeds",
                    seed_text,
                    "--candidate-pool-resolution",
                    "20",
                    "--holdout-resolution",
                    "31",
                    "--output",
                    str(output),
                ]
                subprocess.run(command, cwd=ROOT, check=True)
        workflow_paths = validate(STAGING_ROOT)
        manifest = {
            "study": "adaptive_extension_v1",
            "study_status": "Internal synthetic development study — formal research protocol approval pending.",
            "status": "COMPLETE",
            "completed_trials": 540,
            "completed_evaluation_attempts": 21600,
            "planned_trials": 540,
            "planned_evaluation_attempts": 21600,
            "benchmarks": list(BENCHMARKS),
            "budgets": list(BUDGETS),
            "seeds": list(SEEDS),
            "strategies": list(STRATEGIES),
            "strategy_versions": {
                "rf_uncertainty": "rf-active-v1.0-64trees-depth8-leaf2",
                "rf_boundary": "rf-active-v1.0-64trees-depth8-leaf2",
                "adaptive_boundary_refinement": "hybrid-geometric-v1.0-lhs-global-midpoint",
            },
            "candidate_pool_resolution": 20,
            "holdout_resolution": 31,
            "source_environment": source_environment(),
            "directory_fingerprint": directory_fingerprint(STAGING_ROOT),
            "workflow_count": len(workflow_paths),
        }
        (STAGING_ROOT / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        STAGING_ROOT.rename(FINAL_ROOT)
        print(json.dumps(manifest, indent=2))
    except Exception as exc:
        try:
            partial_count = len(
                [
                    path
                    for path in STAGING_ROOT.rglob("automated-*.json")
                    if "summary" not in path.name
                ]
            )
        except (OSError, RuntimeError):
            partial_count = 0
        manifest = {
            "study": "adaptive_extension_v1",
            "status": "INCOMPLETE",
            "error": f"{type(exc).__name__}: {exc}",
            "completed_trials": partial_count,
        }
        (STAGING_ROOT / "partial_manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        raise


if __name__ == "__main__":
    main()
