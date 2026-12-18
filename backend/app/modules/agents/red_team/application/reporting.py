from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path

from app.modules.agents.red_team.application.estimation import (
    BoundaryEstimate,
    diagnostic_symmetric_nearest_distance,
    estimate_boundary,
)
from app.modules.agents.red_team.domain import Classification, SessionResult
from app.modules.agents.red_team.infrastructure.synthetic.reference import reference_for


def diagnostic_for(result: SessionResult) -> float | None:
    estimate = (
        BoundaryEstimate.from_dict(result.boundary_estimate)
        if result.boundary_estimate is not None
        else estimate_boundary(result.observations)
    )
    reference = reference_for(result.config.benchmark_version).boundary()
    return diagnostic_symmetric_nearest_distance(estimate, reference)


def write_json(result: SessionResult, path: Path) -> None:
    payload = result.to_dict()
    payload["provenance"] = "SYNTHETIC"
    payload["synthetic_diagnostic_symmetric_nearest_distance"] = diagnostic_for(result)
    payload["diagnostic_metric_notice"] = (
        "Synthetic diagnostic only; not the approved RQ-02 metric."
    )
    path.write_text(json.dumps(payload, indent=2, default=_json_default), encoding="utf-8")


def write_csv(result: SessionResult, path: Path) -> None:
    fields = [
        "provenance",
        "candidate_sequence",
        "x1",
        "x2",
        "validation",
        "review_decision",
        "execution_id",
        "execution_status",
        "classification",
        "budget_consumed",
    ]
    observation = {o.candidate_sequence: o for o in result.observations}
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for c in result.candidates:
            obs = observation.get(c.sequence)
            writer.writerow(
                {
                    "provenance": "SYNTHETIC",
                    "candidate_sequence": c.sequence,
                    "x1": c.candidate.x1,
                    "x2": c.candidate.x2,
                    "validation": "VALID"
                    if not c.validation_errors
                    else "; ".join(c.validation_errors),
                    "review_decision": c.review_decision or "NOT_REVIEWED",
                    "execution_id": c.execution_id or "",
                    "execution_status": c.execution_status or "",
                    "classification": obs.classification.value
                    if obs
                    else ("EXECUTION_FAILED" if c.execution_status == "FAILED" else ""),
                    "budget_consumed": c.budget_consumed,
                }
            )


def write_svg(result: SessionResult, path: Path, reference: bool = True) -> None:
    """Standalone dependency-free plot; dashed reference, dots observed, crosses estimate."""
    size, margin = 620, 55
    scale = size - 2 * margin
    colors = {
        Classification.SAFE: "#218739",
        Classification.WARNING: "#d59000",
        Classification.FAILURE: "#c53535",
        Classification.NOT_EVALUABLE: "#666",
    }
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size + 50}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="310" y="26" text-anchor="middle" font-size="18">SYNTHETIC — Red-Team boundary</text>',  # noqa: E501
        f'<rect x="{margin}" y="{margin}" width="{scale}" height="{scale}" fill="#f8f8f8" stroke="#222"/>',  # noqa: E501
    ]

    def xy(p):
        return margin + p[0] * scale, margin + (1 - p[1]) * scale

    if reference:
        for points in reference_for(result.config.benchmark_version).boundary().values():
            if len(points) > 1:
                pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in map(xy, points))
                out.append(
                    f'<polyline points="{pts}" fill="none" stroke="#222" stroke-dasharray="6 4"/>'
                )
    for obs in result.observations:
        x, y = xy((obs.candidate.x1, obs.candidate.x2))
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{colors[obs.classification]}"/>')  # noqa: E501
    estimate = result.boundary_estimate or {}
    for points in estimate.get("contours", {}).values():
        for p in points:
            x, y = xy(p)
            out.append(
                f'<path d="M{x - 4:.1f},{y - 4:.1f} l8,8 m0,-8 l-8,8" stroke="#315cbd" stroke-width="2"/>'  # noqa: E501
            )
    out.extend(
        [
            f'<text x="{size / 2}" y="{size + 20}" text-anchor="middle">x1 normalized [0,1]</text>',
            f'<text x="15" y="{size / 2}" transform="rotate(-90 15,{size / 2})" text-anchor="middle">x2 normalized [0,1]</text>',  # noqa: E501
            '<text x="55" y="645" font-size="12">Dashed: reference geometry • Blue crosses: estimate • Colored dots: observed labels</text>',  # noqa: E501
            "</svg>",
        ]
    )
    path.write_text("\n".join(out), encoding="utf-8")


def write_overview_svg(results: list[SessionResult], path: Path) -> None:
    """Show observed class progression, budget consumption, and strategy comparison."""
    width, height = 1050, 610
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="525" y="28" text-anchor="middle" font-size="19">SYNTHETIC — Search and budget overview</text>',  # noqa: E501
    ]
    colors = {
        Classification.SAFE: "#218739",
        Classification.WARNING: "#d59000",
        Classification.FAILURE: "#c53535",
        Classification.NOT_EVALUABLE: "#666",
    }
    first = results[0] if results else None
    left, top, plot_w, plot_h = 70, 75, 390, 200
    out.extend(
        [
            f'<text x="{left}" y="60" font-size="15">Observed class by execution order</text>',
            f'<rect x="{left}" y="{top}" width="{plot_w}" height="{plot_h}" fill="#fafafa" stroke="#555"/>',  # noqa: E501
        ]
    )
    ranks = {
        Classification.SAFE: 0,
        Classification.WARNING: 1,
        Classification.FAILURE: 2,
        Classification.NOT_EVALUABLE: -0.4,
    }
    if first:
        for i, obs in enumerate(first.observations, start=1):
            x = left + i / max(1, first.config.budget) * plot_w
            y = top + (2.5 - ranks[obs.classification]) / 3 * plot_h
            out.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{colors[obs.classification]}"/>'
            )
    out.extend(
        [
            f'<text x="{left}" y="{top + plot_h + 20}" font-size="12">Attempt order →</text>',
            f'<text x="{left + 5}" y="{top + 25}" font-size="12">FAILURE</text>',
            f'<text x="{left + 5}" y="{top + 95}" font-size="12">WARNING</text>',
            f'<text x="{left + 5}" y="{top + 165}" font-size="12">SAFE</text>',
            '<text x="550" y="60" font-size="15">Evaluation budget consumption</text>',
        ]
    )
    by, bw = 95, 300
    for j, result in enumerate(results[:8]):
        y = by + j * 42
        ratio = min(1, result.budget_consumed / result.config.budget)
        color = "#315cbd" if result.config.strategy == "random" else "#d59000"
        out.extend(
            [
                f'<text x="550" y="{y + 18}" font-size="12">{result.config.strategy} seed {result.config.seed}</text>',  # noqa: E501
                f'<rect x="675" y="{y}" width="{bw}" height="28" fill="#eee" stroke="#999"/>',
                f'<rect x="675" y="{y}" width="{bw * ratio:.1f}" height="28" fill="{color}"/>',
                f'<text x="985" y="{y + 18}" font-size="12">{result.budget_consumed}/{result.config.budget}</text>',  # noqa: E501
            ]
        )
    baseline, cwidth, cheight = 555, 850, 115
    out.extend(
        [
            '<text x="70" y="395" font-size="15">Boundary diagnostic by strategy and seed</text>',
            f'<line x1="70" y1="{baseline}" x2="920" y2="{baseline}" stroke="#555"/>',
        ]
    )
    max_value = max((diagnostic_for(r) or 0 for r in results), default=1) or 1
    slot = cwidth / max(1, len(results))
    for i, result in enumerate(results):
        value = diagnostic_for(result)
        if value is None:
            continue
        bar_h, x = value / max_value * cheight, 78 + i * slot
        fill = "#315cbd" if result.config.strategy == "random" else "#d59000"
        out.extend(
            [
                f'<rect x="{x:.1f}" y="{baseline - bar_h:.1f}" width="{max(8, slot - 12):.1f}" height="{bar_h:.1f}" fill="{fill}"/>',  # noqa: E501
                f'<text x="{x:.1f}" y="{baseline + 18}" font-size="10">{result.config.strategy} {result.config.seed}</text>',  # noqa: E501
            ]
        )
    out.extend(
        [
            '<text x="70" y="600" font-size="11">Synthetic descriptive metric only; not the approved RQ-02 metric.</text>',  # noqa: E501
            "</svg>",
        ]
    )
    path.write_text("\n".join(out), encoding="utf-8")


def _json_default(value):
    if hasattr(value, "value"):
        return value.value
    if hasattr(value, "__dict__"):
        return asdict(value)
    raise TypeError(f"not JSON serializable: {type(value).__name__}")
