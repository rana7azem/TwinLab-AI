
import csv
import json
from html import escape
from pathlib import Path

RESULTS_DIR = Path(__file__).parent / "results"
OUTPUT_DIR = Path(__file__).parent / "visualizations"

FILES = [
    (
        "Gemini 3.5 Flash Lite",
        "gemini_3_5_flash_lite_timed_trial_02_evaluation_v2_1.json",
    ),
    (
        "Gemini 3.1 Flash Lite",
        "gemini_3_1_flash_lite_timed_trial_01_evaluation_v2_1.json",
    ),
    (
        "Gemini 3.5 Flash",
        "gemini_3_5_flash_timed_trial_01_evaluation_v2_1.json",
    ),
]

COLORS = [
    "#94A3B8",
    "#2563EB",
    "#0D9488",
    "#DC2626",
]


def load_results():
    rows = []

    for name, filename in FILES:
        data = json.loads(
            (RESULTS_DIR / filename).read_text(encoding="utf-8")
        )

        if not rows:
            rows.append({
                "model": "Baseline",
                **data["summary"]["baseline"],
            })

        rows.append({
            "model": name,
            **data["summary"]["llm"],
        })

    return rows


def export_csv(rows):
    output_file = OUTPUT_DIR / "model_comparison.csv"

    with output_file.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys()),
        )

        writer.writeheader()
        writer.writerows(rows)


def create_bar_chart(
    rows,
    key,
    title,
    filename,
    maximum,
    percentage=False,
):
    width = 1000
    height = 440

    chart_x = 290
    chart_width = 570

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#FFFFFF"/>',
        '<g font-family="Arial, sans-serif" fill="#172033">',
        '<text x="35" y="45" font-size="26" font-weight="bold">'
        f'{escape(title)}</text>',
        '<text x="35" y="75" font-size="15" fill="#64748B">'
        'TwinLab AI - Engineering Agent - Evaluator V2.1'
        '</text>',
    ]

    for index, row in enumerate(rows):
        y = 120 + index * 65

        value = row[key]

        parts.append(
            f'<text x="35" y="{y + 22}" font-size="17">'
            f'{escape(row["model"])}</text>'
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

            parts.append(
                f'<rect x="{chart_x}" y="{y}" '
                f'width="{bar_width}" height="32" '
                f'rx="5" fill="{COLORS[index]}"/>'
            )

            if percentage:
                label = f"{value * 100:.1f}%"
            else:
                label = f"{value:.3f} s"

        parts.append(
            f'<text x="875" y="{y + 22}" '
            f'font-size="17" font-weight="bold">{label}</text>'
        )

    parts.extend([
        '<text x="35" y="415" font-size="14" fill="#64748B">'
        '8 engineering objectives per method. '
        'N/A means no successful requests.'
        '</text>',
        '</g>',
        '</svg>',
    ])

    output_file = OUTPUT_DIR / filename

    output_file.write_text(
        "\n".join(parts),
        encoding="utf-8",
    )


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    rows = load_results()

    export_csv(rows)

    create_bar_chart(
        rows,
        "execution_success_rate",
        "Execution Success Rate",
        "execution_success.svg",
        maximum=1,
        percentage=True,
    )

    create_bar_chart(
        rows,
        "parameter_adherence",
        "Numerical Parameter Adherence",
        "parameter_adherence.svg",
        maximum=1,
        percentage=True,
    )

    create_bar_chart(
        rows,
        "full_constraint_match_rate",
        "Full Constraint Match Rate",
        "constraint_match.svg",
        maximum=1,
        percentage=True,
    )

    create_bar_chart(
        rows,
        "successful_constraint_match_rate",
        "Constraint Match Among Successful Requests",
        "successful_constraint_match.svg",
        maximum=1,
        percentage=True,
    )

    latency_max = max(
        row["successful_average_response_time_seconds"]
        for row in rows
        if row["successful_average_response_time_seconds"] is not None
    )

    create_bar_chart(
        rows,
        "successful_average_response_time_seconds",
        "Average Successful Response Time",
        "successful_response_time.svg",
        maximum=latency_max * 1.1,
    )

    print("\nVisualization completed successfully.")
    print(f"Output directory: {OUTPUT_DIR}")

    for file in sorted(OUTPUT_DIR.iterdir()):
        print(f"- {file.name}")


if __name__ == "__main__":
    main()
