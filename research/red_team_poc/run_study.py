from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.modules.agents.red_team.algorithms.gpc_model import (
    GaussianProcessClassifierModel,
)
from app.modules.agents.red_team.algorithms.sampling import grid_candidates
from app.modules.agents.red_team.application.reporting import (
    diagnostic_for,
    write_csv,
    write_json,
    write_overview_svg,
    write_svg,
)
from app.modules.agents.red_team.application.service import RedTeamWorkflow
from app.modules.agents.red_team.domain import ParameterSpace, SessionConfig
from app.modules.agents.red_team.infrastructure.execution import (
    SyntheticExecutionAdapter,
)
from app.modules.agents.red_team.infrastructure.synthetic.oracle import (
    SyntheticNonlinearOracle,
    SyntheticOracle,
)
from holdout import build_reference_holdout, classification_metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="SYNTHETIC Red-Team PoC; not vehicle simulation.")
    parser.add_argument("mode", choices=["benchmark", "interactive"])
    parser.add_argument("--strategy", choices=["random", "grid", "sobol", "latin_hypercube", "gpc_uncertainty", "gpc_boundary", "rf_uncertainty", "rf_boundary", "adaptive_boundary_refinement"], default="random")
    parser.add_argument("--strategies", default="random,grid,gpc_uncertainty,gpc_boundary",
                        help="comma-separated strategy list for benchmark mode")
    parser.add_argument("--benchmark", choices=["linear", "nonlinear"], default="linear")
    parser.add_argument("--budget", type=int, default=64)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--noise-probability", type=float, default=0.0)
    parser.add_argument("--seeds", default="17,23,41", help="comma-separated benchmark seeds")
    parser.add_argument("--output", type=Path, default=Path("research/red_team_poc/results"))
    parser.add_argument("--candidate-pool-resolution", type=int, default=20)
    parser.add_argument("--holdout-resolution", type=int, default=31)
    parser.add_argument("--x1-bounds", type=float, nargs=2, default=(0.0, 1.0))
    parser.add_argument("--x2-bounds", type=float, nargs=2, default=(0.0, 1.0))
    parser.add_argument("--grid-resolution", type=int, nargs=2)
    args = parser.parse_args()
    if any(value < 0.0 or value > 1.0 for bounds in (args.x1_bounds, args.x2_bounds) for value in bounds):
        parser.error("synthetic benchmark bounds must stay within normalized [0,1]")
    benchmark_version = "synthetic-2d-v1" if args.benchmark == "linear" else "synthetic-nonlinear-2d-v1"
    oracle_type = SyntheticOracle if args.benchmark == "linear" else SyntheticNonlinearOracle
    evaluator_version = "synthetic-regions-v1" if args.benchmark == "linear" else "synthetic-concentric-regions-v1"
    args.output = args.output / ("interactive" if args.mode == "interactive" else "benchmarks") / args.benchmark
    args.output.mkdir(parents=True, exist_ok=True)
    results = []
    if args.mode == "interactive":
        space = ParameterSpace(tuple(args.x1_bounds), tuple(args.x2_bounds))
        config = SessionConfig(args.strategy, args.budget, args.seed, mode="interactive",
                               noise_probability=args.noise_probability,
                               benchmark_version=benchmark_version, evaluator_version=evaluator_version,
                               space=space,
                               grid_resolution=tuple(args.grid_resolution) if args.grid_resolution else None)

        def review(record):
            answer = input(f"Candidate #{record.sequence} ({record.candidate.x1:.4f}, {record.candidate.x2:.4f}); approve synthetic execution? [y/N] ")
            if answer.strip().lower() in {"q", "quit", "cancel"}:
                return None
            return answer.strip().lower() in {"y", "yes"}

        def show_progress(event):
            if event["event"] == "SYNTHETIC_EXECUTION_STARTED":
                print(f"Progress: synthetic attempts {event['budget_consumed']}/{args.budget}")
            elif event["event"] == "OBSERVATION_RECORDED":
                print(f"Candidate #{event['candidate_sequence']} classified {event['classification']}")
            elif event["event"] == "EXECUTION_FAILURE":
                print(f"Candidate #{event['candidate_sequence']} execution failed")
            elif event["event"] == "LOCAL_REVIEW_DECIDED":
                print(f"Candidate #{event['candidate_sequence']} local PoC decision: {event['decision']}")

        candidate_pool = tuple(grid_candidates(config.space,
                                  args.candidate_pool_resolution ** 2,
                                  (args.candidate_pool_resolution, args.candidate_pool_resolution)))
        result = RedTeamWorkflow(config, SyntheticExecutionAdapter(
            oracle_type(seed=args.seed, noise_probability=args.noise_probability)),
            review=review, on_transition=show_progress,
            candidate_pool=candidate_pool).run()
        estimate = result.boundary_estimate or {}
        contour_counts = {name: len(points) for name, points in estimate.get("contours", {}).items()}
        print(f"Session ended: {result.termination_reason}; estimated contour point counts: {contour_counts}")
        results = [result]
    else:
        seeds = [int(x.strip()) for x in args.seeds.split(",") if x.strip()]
        if not seeds:
            parser.error("at least one seed is required")
        strategies = [item.strip() for item in args.strategies.split(",") if item.strip()]
        allowed = {"random", "grid", "sobol", "latin_hypercube", "gpc_uncertainty", "gpc_boundary", "rf_uncertainty", "rf_boundary", "adaptive_boundary_refinement"}
        if not strategies or any(strategy not in allowed for strategy in strategies):
            parser.error("strategies must be selected from: " + ", ".join(sorted(allowed)))
        resolution = args.candidate_pool_resolution
        space = ParameterSpace(tuple(args.x1_bounds), tuple(args.x2_bounds))
        candidate_pool = tuple(grid_candidates(space, resolution ** 2,
                                               (resolution, resolution)))
        for strategy in strategies:
            for seed in seeds:
                config = SessionConfig(strategy, args.budget, seed,
                                       noise_probability=args.noise_probability,
                                       benchmark_version=benchmark_version,
                                       evaluator_version=evaluator_version, space=space,
                                       grid_resolution=tuple(args.grid_resolution) if args.grid_resolution else None)
                result = RedTeamWorkflow(config, SyntheticExecutionAdapter(
                    oracle_type(seed=seed, noise_probability=args.noise_probability)),
                    candidate_pool=candidate_pool).run()
                results.append(result)
    summary = []
    for i, result in enumerate(results):
        prefix = f"{result.config.mode}-{result.config.strategy}-seed{result.config.seed}-{i}"
        write_json(result, args.output / f"{prefix}.json")
        write_csv(result, args.output / f"{prefix}.csv")
        write_svg(result, args.output / f"{prefix}.svg")
        model_metrics = None
        if len({o.classification for o in result.observations}) >= 2:
            try:
                classifier = GaussianProcessClassifierModel(result.config.space, result.config.seed)
                classifier.fit(result.observations)
                holdout = build_reference_holdout(benchmark_version, result.config.space,
                                                   (args.holdout_resolution, args.holdout_resolution))
                model_metrics = classification_metrics(
                    holdout, classifier.predict_proba(holdout.points)
                )
            except (RuntimeError, ValueError) as exc:
                model_metrics = {"unavailable_reason": str(exc)}
        summary.append({"strategy": result.config.strategy, "strategy_version": result.config.strategy_version,
                        "benchmark_version": benchmark_version, "seed": result.config.seed,
                        "budget": result.config.budget, "consumed": result.budget_consumed,
                        "observations": len(result.observations), "termination": result.termination_reason,
                        "diagnostic": diagnostic_for(result), "holdout_metrics": model_metrics,
                        "selection_records": [
                            {"candidate_sequence": c.sequence, "score": c.selection_score,
                             "rationale": c.selection_rationale, "metadata": c.strategy_metadata}
                            for c in result.candidates if c.selection_score is not None
                        ]})
    write_overview_svg(results, args.output / f"{args.mode}-overview.svg")
    aggregates = {}
    for strategy in sorted({r["strategy"] for r in summary}):
        values = [r["diagnostic"] for r in summary if r["strategy"] == strategy and r["diagnostic"] is not None]
        aggregates[strategy] = {"trials": len(values),
                                "diagnostic_mean": statistics.mean(values) if values else None,
                                "diagnostic_min": min(values) if values else None,
                                "diagnostic_max": max(values) if values else None}
    (args.output / f"{args.mode}-summary.json").write_text(json.dumps({
        "provenance": "SYNTHETIC", "results": summary,
        "descriptive_aggregates": aggregates,
        "comparison_notice": "Descriptive only; no adaptive superiority or RQ-02 claim."}, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
