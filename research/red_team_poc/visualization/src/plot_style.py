"""Shared publication figure conventions and deterministic export helpers."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt

STRATEGY_ORDER = ("random", "grid", "gpc_uncertainty", "gpc_boundary")
ALL_STRATEGY_ORDER = ("random", "grid", "sobol", "latin_hypercube", "gpc_uncertainty", "gpc_boundary")
STRATEGY_LABELS = {
    "random": "Random",
    "grid": "Grid",
    "sobol": "Sobol",
    "latin_hypercube": "Latin Hypercube",
    "gpc_uncertainty": "GPC uncertainty",
    "gpc_boundary": "GPC boundary",
}
STRATEGY_COLORS = {
    "random": "#0072B2",
    "grid": "#009E73",
    "sobol": "#56B4E9",
    "latin_hypercube": "#E69F00",
    "gpc_uncertainty": "#D55E00",
    "gpc_boundary": "#CC79A7",
}
CLASS_ORDER = ("SAFE", "WARNING", "FAILURE")
CLASS_LABELS = {
    "SAFE": "Safe",
    "WARNING": "Warning",
    "FAILURE": "Failure",
}
CLASS_COLORS = {
    "SAFE": "#009E73",
    "WARNING": "#E69F00",
    "FAILURE": "#D55E00",
}
BUDGETS = (20, 40, 60)


def apply_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 11,
            "axes.labelsize": 9,
            "legend.fontsize": 8,
            "figure.titlesize": 13,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.22,
            "grid.linewidth": 0.6,
            "savefig.facecolor": "white",
            "figure.facecolor": "white",
        }
    )


def export_figure(fig: plt.Figure, output_dir: Path, stem: str) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf = output_dir / f"{stem}.pdf"
    fig.savefig(
        pdf,
        bbox_inches="tight",
        metadata={"Creator": "TwinLab Red-Team scientific visualization", "CreationDate": None, "ModDate": None},
    )
    plt.close(fig)
    return [pdf]
