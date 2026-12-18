
import argparse
import json
from html import escape
from pathlib import Path

OUTPUT_DIR = Path(__file__).parent / "visualizations"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input_file", type=Path)
    args = parser.parse_args()

    data = json.loads(
        args.input_file.read_text(encoding="utf-8")
    )

    draft = data["result"]["draft"]
    parameters = draft["parameter_ranges"]

    if len(parameters) != 2:
        print("This visualization requires exactly two parameters.")
        return

    (x_name, x_values), (y_name, y_values) = parameters.items()

    width = max(900, 300 + 80 * len(x_values))
    height = max(600, 250 + 60 * len(y_values))

    left = 180
    right = width - 100
    top = 160
    bottom = height - 150

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="Arial, sans-serif" fill="#172033">',
        '<text x="35" y="42" font-size="25" font-weight="bold">'
        'Engineering Experiment Parameter Space</text>',
        '<text x="35" y="75" font-size="17">'
        f'{escape(draft["scenario"]["name"])}</text>',
        '<text x="35" y="105" font-size="15" fill="#64748B">'
        f'Model: {escape(data["model"])}</text>',
    ]

    for i, value in enumerate(x_values):
        x = left + (right - left) * (i + 0.5) / len(x_values)

        parts.append(
            f'<line x1="{x}" y1="{top}" x2="{x}" y2="{bottom}" '
            'stroke="#CBD5E1" stroke-dasharray="5 5"/>'
        )

        parts.append(
            f'<text x="{x}" y="{bottom + 30}" '
            f'text-anchor="middle" font-size="16">{value:g}</text>'
        )

    for j, value in enumerate(y_values):
        y = bottom - (bottom - top) * (j + 0.5) / len(y_values)

        parts.append(
            f'<line x1="{left}" y1="{y}" x2="{right}" y2="{y}" '
            'stroke="#CBD5E1" stroke-dasharray="5 5"/>'
        )

        parts.append(
            f'<text x="{left - 20}" y="{y + 5}" '
            f'text-anchor="end" font-size="16">{value:g}</text>'
        )

        for i in range(len(x_values)):
            x = left + (right - left) * (i + 0.5) / len(x_values)

            parts.append(
                f'<circle cx="{x}" cy="{y}" r="10" '
                'fill="#2563EB" stroke="white" stroke-width="2"/>'
            )

    parts.extend([
        f'<path d="M{left} {top} V{bottom} H{right}" '
        'fill="none" stroke="#172033" stroke-width="2"/>',
        f'<text x="{(left + right) / 2}" y="{bottom + 65}" '
        f'text-anchor="middle" font-size="18">{escape(x_name)}</text>',
        f'<text transform="translate(45 {(top + bottom) / 2}) '
        f'rotate(-90)" text-anchor="middle" font-size="18">'
        f'{escape(y_name)}</text>',
        f'<text x="35" y="{height - 50}" font-size="15">'
        f'Parameter combinations: {len(x_values) * len(y_values)}'
        f' | Planned runs: {draft["number_of_runs"]}</text>',
        f'<text x="35" y="{height - 25}" font-size="14" fill="#64748B">'
        'Proposed experiment only - No simulation executed.</text>',
        '</g>',
        '</svg>',
    ])

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_file = OUTPUT_DIR / f"{args.input_file.stem}_parameters.svg"

    output_file.write_text(
        "\n".join(parts),
        encoding="utf-8",
    )

    print("Experiment visualization generated successfully.")
    print(f"Saved to: {output_file}")


if __name__ == "__main__":
    main()
