
import csv
import json
from html import escape
from pathlib import Path
from statistics import mean

RESULTS_DIR = Path(__file__).parent / "results"
OUTPUT_DIR = Path(__file__).parent / "final_visualizations"

TIMED_FILES = {
    "Gemini 3.1 Flash Lite": [
        "gemini_3_1_flash_lite_timed_trial_01_evaluation_v2_1.json",
        "gemini_3_1_flash_lite_timed_trial_02_evaluation_v2_1.json",
    ],
    "Gemini 3.5 Flash Lite": [
        "gemini_3_5_flash_lite_timed_trial_02_evaluation_v2_1.json",
        "gemini_3_5_flash_lite_timed_trial_03_evaluation_v2_1.json",
    ],
    "Gemini 3.5 Flash": [
        "gemini_3_5_flash_timed_trial_01_evaluation_v2_1.json",
    ],
}

HELDOUT_FILES = {
    "Gemini 3.1 Flash Lite": [
        "gemini_3_1_flash_lite_heldout_trial_01.json",
    ],
    "Gemini 3.5 Flash Lite": [
        "gemini_3_5_flash_lite_heldout_trial_01.json",
    ],
}

COLORS = {
    "Baseline": "#94A3B8",
    "Gemini 3.1 Flash Lite": "#0D9488",
    "Gemini 3.5 Flash Lite": "#2563EB",
    "Gemini 3.5 Flash": "#DC2626",
}


def load_records(files, mode, expected_count):
    records = []

    for filename in files:
        data = json.loads(
            (RESULTS_DIR / filename).read_text(encoding="utf-8")
        )

        evaluations = (
            data["evaluations"]
            if isinstance(data, dict)
            else data
        )

        group = [
            item for item in evaluations
            if item["mode"] == mode
        ]

        if len(group) != expected_count:
            raise ValueError(f"Incomplete benchmark file: {filename}")

        records.extend(group)

    return records


def summarize(records, model, dataset):
    successful = [
        item for item in records
        if item["success"]
    ]

    matched = sum(
        item["all_constraints_matched"]
        for item in records
    )

    return {
        "dataset": dataset,
        "model": model,
        "attempts": len(records),
        "successful": len(successful),
        "failed": len(records) - len(successful),
        "execution_success_rate": len(successful) / len(records),
        "full_constraint_match_rate": matched / len(records),
        "successful_constraint_match_rate": (
            mean(
                item["all_constraints_matched"]
                for item in successful
            )
            if successful else None
        ),
        "successful_average_response_time_seconds": (
            mean(
                item["response_time_seconds"]
                for item in successful
            )
            if successful else None
        ),
    }


def build_rows(file_groups, dataset, expected_count):
    rows = []

    first_file = next(iter(file_groups.values()))[0]

    baseline = load_records(
        [first_file],
        "baseline",
        expected_count,
    )

    rows.append(
        summarize(baseline, "Baseline", dataset)
    )

    for model, filenames in file_groups.items():
        records = load_records(
            filenames,
            "llm",
            expected_count,
        )

        rows.append(
            summarize(records, model, dataset)
        )

    return rows


def create_chart(
    rows,
    key,
    title,
    filename,
    percentage=True,
):
    width = 1050
    height = 160 + len(rows) * 65

    chart_x = 330
    chart_width = 560

    maximum = 1 if percentage else max(
        row[key] for row in rows
        if row[key] is not None
    ) * 1.1

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="Arial, sans-serif" fill="#172033">',
        '<text x="35" y="40" font-size="26" font-weight="bold">'
        f'{escape(title)}</text>',
        '<text x="35" y="70" font-size="15" fill="#64748B">'
        'TwinLab AI - Engineering Agent PoC'
        '</text>',
    ]

    for index, row in enumerate(rows):
        y = 100 + index * 65

        name = f'{row["model"]} (n={row["attempts"]})'
        value = row[key]

        parts.append(
            f'<text x="35" y="{y + 22}" font-size="16">'
            f'{escape(name)}</text>'
        )

        parts.append(
            f'<rect x="{chart_x}" y="{y}" '
            f'width="{chart_width}" height="32" '
            'rx="5" fill="#E2E8F0"/>'
        )

        if value is None:
            label = "N/A"

        else:
            bar_width = chart_width * value / maximum
            color = COLORS[row["model"]]

            parts.append(
                f'<rect x="{chart_x}" y="{y}" '
                f'width="{bar_width}" height="32" '
                f'rx="5" fill="{color}"/>'
            )

            label = (
                f"{value * 100:.2f}%"
                if percentage
                else f"{value:.3f} s"
            )

        parts.append(
            f'<text x="910" y="{y + 22}" font-size="16" '
            f'font-weight="bold">{label}</text>'
        )

    parts.extend([
        f'<text x="35" y="{height - 25}" font-size="14" fill="#64748B">'
        'n = number of attempts. N/A = no successful requests.'
        '</text>',
        '</g>',
        '</svg>',
    ])

    (OUTPUT_DIR / filename).write_text(
        "\n".join(parts),
        encoding="utf-8",
    )


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    timed = build_rows(TIMED_FILES, "timed", 8)
    heldout = build_rows(HELDOUT_FILES, "heldout", 3)

    rows = timed + heldout

    with (OUTPUT_DIR / "final_comparison.csv").open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys()),
        )
        writer.writeheader()
        writer.writerows(rows)

    create_chart(
        timed,
        "execution_success_rate",
        "Timed Benchmark - Execution Success",
        "final_execution_success.svg",
    )

    create_chart(
        timed,
        "full_constraint_match_rate",
        "Timed Benchmark - Full Constraint Match",
        "final_constraint_match.svg",
    )

    create_chart(
        timed,
        "successful_constraint_match_rate",
        "Constraint Match Among Successful Requests",
        "final_successful_constraint_match.svg",
    )

    create_chart(
        timed,
        "successful_average_response_time_seconds",
        "Average Successful Response Time",
        "final_response_time.svg",
        percentage=False,
    )

    create_chart(
        heldout,
        "full_constraint_match_rate",
        "Held-out Scenario Evaluation",
        "final_heldout_match.svg",
    )

    create_chart(
        heldout,
        "successful_average_response_time_seconds",
        "Held-out Successful Response Time",
        "final_heldout_latency.svg",
        percentage=False,
    )

    print("\nFinal visualizations generated successfully.")
    print(f"Output directory: {OUTPUT_DIR}")

    for file in sorted(OUTPUT_DIR.iterdir()):
        print(f"- {file.name}")


if __name__ == "__main__":
    main()
