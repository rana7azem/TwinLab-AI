
import argparse
import json
import subprocess
import sys
from pathlib import Path
from time import perf_counter

from benchmarks import benchmark_engineering as runner
from benchmarks.evaluate_results import (
    matches_condition,
    matches_parameter,
)

SCENARIOS = [
    {
        "id": "H01",
        "name": "Autonomous reverse parking",
        "objective": (
            "Evaluate autonomous reverse parking at reversing "
            "speeds of 2, 4 and 6 km/h and obstacle distances "
            "of 0.5, 1 and 1.5 meters."
        ),
        "parameters": [
            (["speed", "velocity"], [2, 4, 6]),
            (["distance", "clearance"], [0.5, 1, 1.5]),
        ],
        "conditions": [
            (("name", "environment"), ["parking"]),
            (("name", "environment"), ["reverse", "reversing", "backward"]),
        ],
    },
    {
        "id": "H02",
        "name": "Roundabout entry",
        "objective": (
            "Evaluate autonomous roundabout entry under moderate "
            "traffic at entry speeds of 15, 25 and 35 km/h with "
            "circulating vehicle time gaps of 2, 4 and 6 seconds."
        ),
        "parameters": [
            (["speed", "velocity"], [15, 25, 35]),
            (["gap", "headway"], [2, 4, 6]),
        ],
        "conditions": [
            (("name", "environment"), ["roundabout"]),
            (("traffic_level",), ["moderate", "medium"]),
        ],
    },
    {
        "id": "H03",
        "name": "Hill-start performance",
        "objective": (
            "Evaluate autonomous vehicle hill-start performance "
            "with uphill road gradients of 5, 10 and 15 percent "
            "and vehicle masses of 1200, 1600 and 2000 kg."
        ),
        "parameters": [
            (["gradient", "grade", "slope"], [5, 10, 15]),
            (["mass", "weight"], [1200, 1600, 2000]),
        ],
        "conditions": [
            (
                ("name", "environment"),
                ["hill start", "hillstart", "uphill", "incline"],
            ),
        ],
    },
]


def score_result(result, scenario):
    draft = result.get("draft") or {}

    parameter_checks = [
        matches_parameter(
            draft.get("parameter_ranges", {}),
            aliases,
            values,
        )
        for aliases, values in scenario["parameters"]
    ]

    condition_checks = [
        matches_condition(
            draft.get("scenario", {}),
            fields,
            aliases,
        )
        for fields, aliases in scenario["conditions"]
    ]

    result["all_constraints_matched"] = (
        result["success"]
        and result["valid"]
        and all(parameter_checks)
        and all(condition_checks)
    )

    return result


def evaluate_with_timeout(scenario):
    start = perf_counter()

    try:
        process = subprocess.run(
            [
                sys.executable,
                "-m",
                "benchmarks.benchmark_heldout",
                "--worker",
                scenario["id"],
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            check=True,
        )

        result = json.loads(process.stdout)

        result["worker_elapsed_seconds"] = round(
            perf_counter() - start,
            4,
        )

        return result

    except subprocess.TimeoutExpired:
        error = "Timeout"

    except Exception as exc:
        error = type(exc).__name__

    return runner.failure_result(
        scenario,
        True,
        perf_counter() - start,
        error,
    )


def main():
    parser = argparse.ArgumentParser()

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

        print(json.dumps(runner.evaluate_scenario(scenario, True)))
        return

    model = runner.get_model()
    slug = model.replace(".", "_").replace("-", "_")

    output_dir = Path(__file__).parent / "results"
    output_dir.mkdir(exist_ok=True)

    output_file = output_dir / f"{slug}_heldout_trial_01.json"

    if output_file.exists():
        print(f"Results already exist: {output_file}")
        return

    results = []

    for scenario in SCENARIOS:
        for use_llm in [False, True]:
            print(
                f"\n{scenario['id']} | "
                f"{'LLM' if use_llm else 'Baseline'} | Running...",
                flush=True,
            )

            if use_llm:
                result = evaluate_with_timeout(scenario)
            else:
                result = runner.evaluate_scenario(scenario, False)

            result = score_result(result, scenario)
            results.append(result)

            runner.save_results(output_file, results)

            print(
                f"Success: {result['success']} | "
                f"Constraint match: {result['all_constraints_matched']} | "
                f"Time: {result['response_time_seconds']}s | "
                f"Error: {result['error']}"
            )

    print("\nHELD-OUT EVALUATION SUMMARY")
    print("-" * 50)

    for mode in ["baseline", "llm"]:
        group = [
            result for result in results
            if result["mode"] == mode
        ]

        successful = sum(result["success"] for result in group)
        matched = sum(
            result["all_constraints_matched"]
            for result in group
        )

        print(
            f"{mode.upper()} | "
            f"Success: {successful}/{len(group)} | "
            f"Full match: {matched}/{len(group)}"
        )

    print(f"\nResults saved to: {output_file}")


if __name__ == "__main__":
    main()
