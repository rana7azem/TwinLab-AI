"""Seed distributions and paired strategy-versus-Grid contrasts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from .aggregation import metric_values
from .plot_style import (
    BUDGETS,
    STRATEGY_COLORS,
    STRATEGY_ORDER,
    apply_style,
    export_figure,
)
from .statistical_analysis import all_vs_grid


def plot_seed_distributions(data: Any, output_dir: Path) -> list[Path]:
    apply_style()
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.7), sharey=False)
    for ax, (benchmark, budget) in zip(
        axes.ravel(),
        [(benchmark, budget) for benchmark in ("linear", "nonlinear") for budget in BUDGETS],
        strict=True,
    ):
        for index, strategy in enumerate(STRATEGY_ORDER, start=1):
            values = [v for v in metric_values(data.trials, benchmark, budget, strategy, "common_boundary_error") if v is not None]
            if strategy == "grid":
                if values:
                    unique = set(values)
                    if len(unique) != 1:
                        raise ValueError(f"Grid trajectory is not deterministic for {benchmark}/{budget}")
                    ax.scatter([index], [values[0]], marker="D", s=55, color=STRATEGY_COLORS[strategy], zorder=4)
                    ax.annotate("fixed path", (index, values[0]), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=7)
            elif values:
                artist = ax.boxplot(values, positions=[index], widths=0.58, patch_artist=True, showfliers=False, medianprops={"color": "#202020", "linewidth": 1.3})
                artist["boxes"][0].set_facecolor(STRATEGY_COLORS[strategy])
                artist["boxes"][0].set_alpha(0.55)
        ax.set_xticks(range(1, 5), ["Random", "Grid\n(fixed)", "GPC-U", "GPC-B"], rotation=15)
        ax.set_title(f"{benchmark.capitalize()} · budget {budget}")
        ax.set_ylabel("Common boundary error")
        ax.grid(axis="x", visible=False)
    fig.suptitle("Seed-level common boundary error distributions", y=1.01)
    fig.text(
        0.5,
        -0.005,
        "Boxes show stochastic-seed distributions. Grid is shown as one fixed trajectory per benchmark/budget; its 30 paired rows are not independent search replications.",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout()
    return export_figure(fig, output_dir, "paired_seed_distributions")


def plot_paired_differences_vs_grid(data: Any, output_dir: Path) -> list[Path]:
    apply_style()
    contrasts = {
        (item.benchmark, item.budget, item.strategy): item
        for item in all_vs_grid(data.trials)
    }
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.7), sharey=True)
    for ax, (benchmark, budget) in zip(
        axes.ravel(),
        [(benchmark, budget) for benchmark in ("linear", "nonlinear") for budget in BUDGETS],
        strict=True,
    ):
        ax.axhline(0.0, color="#555555", linewidth=1, linestyle="--")
        for pos, strategy in enumerate(("random", "gpc_uncertainty", "gpc_boundary"), start=1):
            item = contrasts[(benchmark, budget, strategy)]
            diffs = [value for _, value in item.differences]
            if diffs:
                jitter = np.linspace(-0.10, 0.10, len(diffs))
                ax.scatter(pos + jitter, diffs, s=13, alpha=0.35, color=STRATEGY_COLORS[strategy], edgecolors="none")
            if item.mean_difference is not None and item.lower_95 is not None and item.upper_95 is not None:
                ax.errorbar(
                    [pos],
                    [item.mean_difference],
                    yerr=[[item.mean_difference - item.lower_95], [item.upper_95 - item.mean_difference]],
                    marker="D",
                    color=STRATEGY_COLORS[strategy],
                    capsize=3,
                    linewidth=1.5,
                    markersize=4,
                )
                ax.annotate(f"n={item.n_pairs}", (pos, item.mean_difference), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=7)
        ax.set_xticks([1, 2, 3], ["Random", "GPC-U", "GPC-B"], rotation=15)
        ax.set_title(f"{benchmark.capitalize()} · budget {budget}")
        ax.grid(axis="x", visible=False)
    axes[0, 0].set_ylabel("Paired common-error difference vs Grid\n(strategy − Grid; negative favors strategy)")
    axes[1, 0].set_ylabel("Paired common-error difference vs Grid\n(strategy − Grid; negative favors strategy)")
    fig.suptitle("Paired seed differences versus the fixed Grid trajectory", y=1.01)
    fig.text(
        0.5,
        -0.005,
        "Dots are paired per-seed differences. Diamonds and bars are mean and unadjusted exploratory 95% paired t intervals. Grid is one deterministic trajectory per cell, not 30 independent runs.",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout()
    return export_figure(fig, output_dir, "paired_differences_vs_grid")
