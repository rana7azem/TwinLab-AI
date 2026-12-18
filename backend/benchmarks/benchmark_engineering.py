
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from time import perf_counter

TIMEOUT_SECONDS = 30

SCENARIOS = [
    {
        "id": "S01",
        "name": "Emergency braking in heavy rain",
        "objective": (
            "Test emergency braking under heavy rain "
            "at speeds of 30, 50 and 70 km/h."
        ),
    },
    {
        "id": "S02",
        "name": "Pedestrian crossing at night",
        "objective": (
            "Test pedestrian detection and emergency braking "
            "at night at speeds of 20, 40 and 60 km/h."
        ),
    },
    {
        "id": "S03",
        "name": "Highway lane changing",
        "objective": (
            "Evaluate autonomous highway lane changing "
            "at speeds of 80, 100 and 120 km/h "
            "with vehicle gaps of 10, 20 and 30 meters."
        ),
    },
    {
        "id": "S04",
        "name": "Driving under dense fog",
        "objective": (
            "Evaluate autonomous vehicle performance in dense fog "
            "with visibility distances of 20, 50 and 100 meters."
        ),
    },
    {
        "id": "S05",
        "name": "Adaptive cruise control",
        "objective": (
            "Test adaptive cruise control with following distances "
            "of 10, 20 and 30 meters and lead vehicle speeds "
            "of 40, 60 and 80 km/h."
        ),
    },
    {
        "id": "S06",
        "name": "Intersection collision avoidance",
        "objective": (
            "Evaluate collision avoidance at an urban intersection "
            "with approach speeds of 20, 30 and 40 km/h "
            "under high traffic density."
        ),
    },
    {
        "id": "S07",
        "name": "Sensor degradation",
        "objective": (
            "Evaluate autonomous vehicle perception with sensor "
            "noise levels of 0.1, 0.2 and 0.3."
        ),
    },
    {
        "id": "S08",
        "name": "Emergency braking on icy roads",
        "objective": (
            "Test emergency braking on icy roads at speeds "
            "of 20, 40 and 60 km/h with friction coefficients "
            "of 0.1, 0.2 and 0.3."
        ),
    },
]


def get_model():
    return os.getenv(
        "ENGINEERING_LLM_MODEL",
        "gemini-3.5-flash-lite",
    )


def result_metadata(scenario, use_llm):
    return {
        "scenario_id": scenario["id"],
        "scenario_name": scenario["name"],
        "objective": scenario["objective"],
        "mode": "llm" if use_llm else "baseline",
        "model": get_model() if use_llm else "deterministic",
    }


def failure_result(scenario, use_llm, elapsed, error):
    return {
        **result_metadata(scenario, use_llm),
        "success": False,
        "valid": False,
        "validation_errors": [],
        "response_time_seconds": round(elapsed, 4),
        "parameter_count": 0,
        "metric_count": 0,
        "number_of_runs": 0,
        "draft": {},
        "mock_scenario": None,
        "error": error,
    }


def evaluate_scenario(scenario, use_llm):
    from app.modules.agents.engineering_agent.graph import (
        create_experiment_draft,
    )

    start = perf_counter()

    try:
        result = create_experiment_draft(
            scenario["objective"],
            use_llm=use_llm,
        )

        elapsed = perf_counter() - start
        draft = result["draft"]

        return {
            **result_metadata(scenario, use_llm),
            "success": True,
            "valid": result["validation"]["valid"],
            "validation_errors": result["validation"]["errors"],
            "response_time_seconds": round(elapsed, 4),
            "parameter_count": len(draft["parameter_ranges"]),
            "metric_count": len(draft["evaluation_metrics"]),
            "number_of_runs": draft["number_of_runs"],
            "draft": draft,
            "mock_scenario": result["scenario"],
            "error": None,
        }

    except Exception as error:
        return failure_result(
            scenario,
            use_llm,
            perf_counter() - start,
            type(error).__name__,
        )


def evaluate_with_timeout(scenario, use_llm):
    if not use_llm:
        return evaluate_scenario(scenario, False)

    start = perf_counter()

    command = [
        sys.executable,
        "-m",
        "benchmarks.benchmark_engineering",
        "--worker",
        scenario["id"],
    ]

    try:
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=TIMEOUT_SECONDS,
            check=True,
        )

        result = json.loads(process.stdout)

        result["worker_elapsed_seconds"] = round(
            perf_counter() - start,
            4,
        )

        return result

    except subprocess.TimeoutExpired:
        return failure_result(
            scenario,
            True,
            perf_counter() - start,
            "Timeout",
        )

    except Exception as error:
        return failure_result(
            scenario,
            True,
            perf_counter() - start,
            type(error).__name__,
        )


def save_results(output_file, results):
    temporary_file = output_file.with_suffix(".tmp")

    temporary_file.write_text(
        json.dumps(results, indent=2),
        encoding="utf-8",
    )

    temporary_file.replace(output_file)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--trial",
        type=int,
        default=1,
    )

    parser.add_argument(
        "--resume",
        action="store_true",
    )

    parser.add_argument(
        "--worker",
        choices=[scenario["id"] for scenario in SCENARIOS],
    )

    args = parser.parse_args()

    if args.worker:
        scenario = next(
            item for item in SCENARIOS
            if item["id"] == args.worker
        )

        result = evaluate_scenario(scenario, True)
        print(json.dumps(result))
        return

    if args.trial < 1:
        parser.error("--trial must be greater than zero")

    model = get_model()

    output_dir = Path(__file__).parent / "results"
    output_dir.mkdir(exist_ok=True)

    model_slug = model.replace("-", "_").replace(".", "_")

    output_file = output_dir / (
        f"{model_slug}_timed_trial_{args.trial:02d}.json"
    )

    results = []

    if output_file.exists():
        if not args.resume:
            print(f"Results file already exists: {output_file}")
            print("Use --resume or choose another trial number.")
            return

        results = json.loads(
            output_file.read_text(encoding="utf-8")
        )

    completed = {
        (result["scenario_id"], result["mode"])
        for result in results
    }

    print(f"\nModel: {model}")
    print(f"Timeout: {TIMEOUT_SECONDS} seconds")
    print(f"Trial: {args.trial}")
    print(f"Previously completed: {len(results)}/16\n")

    try:
        for scenario in SCENARIOS:
            for use_llm in [False, True]:
                mode = "llm" if use_llm else "baseline"

                if (scenario["id"], mode) in completed:
                    print(f"{scenario['id']} | {mode} | Skipped")
                    continue

                print(
                    f"{scenario['id']} | {mode} | Running...",
                    flush=True,
                )

                result = evaluate_with_timeout(
                    scenario,
                    use_llm,
                )

                results.append(result)
                save_results(output_file, results)

                print(
                    f"{result['scenario_id']} | "
                    f"{result['mode']} | "
                    f"Success: {result['success']} | "
                    f"Valid: {result['valid']} | "
                    f"Time: {result['response_time_seconds']}s | "
                    f"Error: {result['error']}",
                    flush=True,
                )

    except KeyboardInterrupt:
        save_results(output_file, results)

        print("\nBenchmark interrupted.")
        print(f"Saved evaluations: {len(results)}/16")
        print(f"Results saved to: {output_file}")
        print("Use --resume to continue.")
        return

    print("\nBenchmark completed.")
    print(f"Total evaluations: {len(results)}")
    print(f"Results saved to: {output_file}")


if __name__ == "__main__":
    main()
