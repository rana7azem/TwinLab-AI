"""Exploratory kernel fits on archived training prefixes; never reads holdout labels."""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from sklearn.exceptions import ConvergenceWarning
from sklearn.gaussian_process import GaussianProcessClassifier
from sklearn.gaussian_process.kernels import RBF, ConstantKernel, Matern


def main() -> None:
    source_root = ROOT / "research/red_team_poc/results/adaptive_comparison"
    output = ROOT / "research/red_team_poc/results/gpc_kernel_ablations_v2.json"
    configs = {
        "rbf_historical": (
            lambda: ConstantKernel(1.0, (1e-3, 1e3)) * RBF([0.25, 0.25], (0.03, 2.0)),
            0,
        ),
        "matern_1_5": (
            lambda: (
                ConstantKernel(1.0, (1e-3, 1e3))
                * Matern([0.25, 0.25], (0.03, 2.0), nu=1.5)
            ),
            0,
        ),
        "matern_2_5": (
            lambda: (
                ConstantKernel(1.0, (1e-3, 1e3))
                * Matern([0.25, 0.25], (0.03, 2.0), nu=2.5)
            ),
            0,
        ),
        "rbf_tighter_bounds": (
            lambda: ConstantKernel(1.0, (1e-2, 1e2)) * RBF([0.25, 0.25], (0.05, 1.0)),
            0,
        ),
        "rbf_one_restart": (
            lambda: ConstantKernel(1.0, (1e-3, 1e3)) * RBF([0.25, 0.25], (0.03, 2.0)),
            1,
        ),
    }
    prefixes = (("nonlinear", 10), ("nonlinear", 12), ("nonlinear", 20), ("linear", 20))
    results = []
    for benchmark, prefix in prefixes:
        path = (
            source_root
            / benchmark
            / "30_paired_seed_corrected"
            / "gpc_uncertainty-seed17-workflow.json"
        )
        workflow = json.loads(path.read_text(encoding="utf-8"))
        records = workflow["candidates"][:prefix]
        x = [[item["candidate"]["x1"], item["candidate"]["x2"]] for item in records]
        y = [item["classification"] for item in records]
        for name, (kernel_factory, restarts) in configs.items():
            model = GaussianProcessClassifier(
                kernel=kernel_factory(),
                optimizer="fmin_l_bfgs_b",
                n_restarts_optimizer=restarts,
                max_iter_predict=100,
                random_state=17,
                multi_class="one_vs_rest",
                n_jobs=1,
            )
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always", ConvergenceWarning)
                model.fit(x, y)
            estimators = model.base_estimator_.estimators_
            results.append(
                {
                    "benchmark": benchmark,
                    "seed": 17,
                    "prefix": prefix,
                    "class_counts": {label: y.count(label) for label in sorted(set(y))},
                    "configuration": name,
                    "n_restarts_optimizer": restarts,
                    "warning_count": sum(
                        issubclass(item.category, ConvergenceWarning)
                        for item in captured
                    ),
                    "warning_messages": [str(item.message) for item in captured],
                    "learned_kernels": [
                        str(estimator.kernel_) for estimator in estimators
                    ],
                }
            )
    output.write_text(
        json.dumps(
            {
                "provenance": "SYNTHETIC_EXPLORATORY_TRAINING_PREFIX_ABLATION",
                "holdout_accessed": False,
                "scikit_learn_version": __import__("sklearn").__version__,
                "optimizer": "fmin_l_bfgs_b; n_restarts_optimizer=0",
                "results": results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(output)


if __name__ == "__main__":
    main()
