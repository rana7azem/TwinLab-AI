
import argparse
import json
import re
from pathlib import Path
from statistics import mean

EVALUATOR_VERSION = "2.1"

EXPECTED = {
    "S01": {
        "parameters": [
            (["speed", "velocity"], [30, 50, 70]),
        ],
        "conditions": [
            (("weather",), ["heavy rain"]),
        ],
    },
    "S02": {
        "parameters": [
            (["speed", "velocity"], [20, 40, 60]),
        ],
        "conditions": [
            (
                ("name", "environment", "weather"),
                ["night", "nighttime", "night time"],
            ),
            (("name",), ["pedestrian"]),
        ],
    },
    "S03": {
        "parameters": [
            (["speed", "velocity"], [80, 100, 120]),
            (["gap"], [10, 20, 30]),
        ],
        "conditions": [
            (("environment",), ["highway"]),
            (("name",), ["lane chang"]),
        ],
    },
    "S04": {
        "parameters": [
            (["visibility"], [20, 50, 100]),
        ],
        "conditions": [
            (("weather",), ["dense fog"]),
        ],
    },
    "S05": {
        "parameters": [
            (["following distance"], [10, 20, 30]),
            (
                [
                    "lead vehicle speed",
                    "lead speed",
                    "lead vehicle velocity",
                    "lead velocity",
                ],
                [40, 60, 80],
            ),
        ],
        "conditions": [
            (("name",), ["adaptive cruise control", "acc"]),
        ],
    },
    "S06": {
        "parameters": [
            (["speed", "velocity"], [20, 30, 40]),
        ],
        "conditions": [
            (("environment",), ["urban"]),
            (("traffic_level",), ["high", "heavy"]),
            (("name",), ["intersection"]),
        ],
    },
    "S07": {
        "parameters": [
            (["noise"], [0.1, 0.2, 0.3]),
        ],
        "conditions": [
            (("name",), ["noise", "sensor degradation"]),
        ],
    },
    "S08": {
        "parameters": [
            (["speed", "velocity"], [20, 40, 60]),
            (["friction"], [0.1, 0.2, 0.3]),
        ],
        "conditions": [
            (("road_surface",), ["icy", "ice"]),
        ],
    },
}


def normalize(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def matches_text(text, aliases):
    normalized = normalize(text)

    return any(
        normalize(alias) in normalized
        for alias in aliases
    )


def matches_parameter(parameters, aliases, expected_values):
    for name, values in parameters.items():
        if matches_text(name, aliases):
            actual = sorted(round(float(v), 6) for v in values)
            expected = sorted(round(float(v), 6) for v in expected_values)

            if actual == expected:
                return True

    return False


def matches_condition(scenario, fields, aliases):
    return any(
        matches_text(scenario.get(field, ""), aliases)
        for field in fields
    )


def classify_error(result):
    if result["success"]:
        return None

    error = result.get("error") or "UnknownError"
    normalized = error.lower()

    if "timeout" in normalized or "deadlineexceeded" in normalized:
        return "timeout"

    if "apierror" in normalized:
        return "api_error"

    if "resourceexhausted" in normalized:
        return "api_error"

    if "validationerror" in normalized:
        return "validation_error"

    return "other_error"


def evaluate_result(result):
    expected = EXPECTED[result["scenario_id"]]
    draft = result.get("draft") or {}
    parameters = draft.get("parameter_ranges", {})
    scenario = draft.get("scenario", {})

    parameter_checks = [
        matches_parameter(parameters, aliases, values)
        for aliases, values in expected["parameters"]
    ]

    condition_checks = [
        matches_condition(scenario, fields, aliases)
        for fields, aliases in expected["conditions"]
    ]

    if not result["success"]:
        parameter_checks = [False] * len(parameter_checks)
        condition_checks = [False] * len(condition_checks)

    return {
        "scenario_id": result["scenario_id"],
        "mode": result["mode"],
        "model": result["model"],
        "success": result["success"],
        "valid": result["valid"],
        "response_time_seconds": result["response_time_seconds"],
        "worker_elapsed_seconds": result.get("worker_elapsed_seconds"),
        "parameter_adherence": mean(parameter_checks),
        "condition_adherence": mean(condition_checks),
        "all_parameters_matched": all(parameter_checks),
        "all_conditions_matched": all(condition_checks),
        "all_constraints_matched": (
            all(parameter_checks) and all(condition_checks)
        ),
        "parameter_count": result.get("parameter_count", 0),
        "metric_count": result.get("metric_count", 0),
        "error": result.get("error"),
        "error_category": classify_error(result),
    }


def summarize(results):
    successful = [
        result for result in results
        if result["success"]
    ]

    worker_times = [
        result["worker_elapsed_seconds"]
        for result in results
        if result["worker_elapsed_seconds"] is not None
    ]

    return {
        "total_evaluations": len(results),
        "successful_evaluations": len(successful),
        "failed_evaluations": len(results) - len(successful),
        "execution_success_rate": mean(
            r["success"] for r in results
        ),
        "validation_rate": mean(
            r["valid"] for r in results
        ),
        "parameter_adherence": mean(
            r["parameter_adherence"] for r in results
        ),
        "condition_adherence": mean(
            r["condition_adherence"] for r in results
        ),
        "full_parameter_match_rate": mean(
            r["all_parameters_matched"] for r in results
        ),
        "full_constraint_match_rate": mean(
            r["all_constraints_matched"] for r in results
        ),
        "average_response_time_seconds": mean(
            r["response_time_seconds"] for r in results
        ),
        "average_parameter_count": mean(
            r["parameter_count"] for r in results
        ),
        "average_metric_count": mean(
            r["metric_count"] for r in results
        ),
        "successful_parameter_match_rate": (
            mean(r["all_parameters_matched"] for r in successful)
            if successful else None
        ),
        "successful_constraint_match_rate": (
            mean(r["all_constraints_matched"] for r in successful)
            if successful else None
        ),
        "successful_average_response_time_seconds": (
            mean(r["response_time_seconds"] for r in successful)
            if successful else None
        ),
        "successful_average_parameter_count": (
            mean(r["parameter_count"] for r in successful)
            if successful else None
        ),
        "successful_average_metric_count": (
            mean(r["metric_count"] for r in successful)
            if successful else None
        ),
        "average_recorded_worker_time_seconds": (
            mean(worker_times) if worker_times else None
        ),
        "timeout_count": sum(
            r["error_category"] == "timeout"
            for r in results
        ),
        "api_error_count": sum(
            r["error_category"] == "api_error"
            for r in results
        ),
        "validation_error_count": sum(
            r["error_category"] == "validation_error"
            for r in results
        ),
        "other_error_count": sum(
            r["error_category"] == "other_error"
            for r in results
        ),
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "input_file",
        type=Path,
    )

    args = parser.parse_args()

    raw_results = json.loads(
        args.input_file.read_text(encoding="utf-8")
    )

    evaluated = [
        evaluate_result(result)
        for result in raw_results
    ]

    summary = {}

    print(f"\nEvaluator version: {EVALUATOR_VERSION}")

    for mode in ["baseline", "llm"]:
        group = [
            result for result in evaluated
            if result["mode"] == mode
        ]

        if not group:
            continue

        summary[mode] = summarize(group)

        print(f"\n{mode.upper()}")
        print("-" * 50)

        for key, value in summary[mode].items():
            if value is None:
                print(f"{key}: N/A")
            elif "rate" in key or "adherence" in key:
                print(f"{key}: {value:.2%}")
            elif isinstance(value, int):
                print(f"{key}: {value}")
            else:
                print(f"{key}: {value:.4f}")

    output = {
        "evaluator_version": EVALUATOR_VERSION,
        "source": args.input_file.name,
        "summary": summary,
        "evaluations": evaluated,
    }

    output_file = args.input_file.with_name(
        f"{args.input_file.stem}_evaluation_v2_1.json"
    )

    output_file.write_text(
        json.dumps(output, indent=2),
        encoding="utf-8",
    )

    print(f"\nEvaluation saved to: {output_file}")


if __name__ == "__main__":
    main()
