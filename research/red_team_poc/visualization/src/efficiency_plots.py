"""Runtime, warning, and attempt-versus-error visualizations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from .aggregation import metric_values, select_trials, summarize
from .plot_style import (
    BUDGETS,
    STRATEGY_COLORS,
    STRATEGY_LABELS,
    STRATEGY_ORDER,
    apply_style,
    export_figure,
)


def plot_computational_efficiency(data: Any, output_dir: Path) -> list[Path]:
    apply_style()
    fig = plt.figure(figsize=(12.8, 8.0))
    grid = fig.add_gridspec(2, 2, height_ratios=(1.05, 0.95))
    runtime_axes = [fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1], sharey=None)]
    warning_axes = [fig.add_subplot(grid[1, 0]), fig.add_subplot(grid[1, 1])]
    for ax, benchmark in zip(runtime_axes, ("linear", "nonlinear"), strict=True):
        for strategy in STRATEGY_ORDER:
            means, deviations = [], []
            for budget in BUDGETS:
                summary = summarize(metric_values(data.trials, benchmark, budget, strategy, "runtime_total_seconds"))
                means.append(np.nan if summary.mean is None else summary.mean)
                deviations.append(0.0 if summary.sample_sd is None else summary.sample_sd)
            ax.errorbar(
                BUDGETS,
                means,
                yerr=deviations,
                color=STRATEGY_COLORS[strategy],
                marker="o",
                capsize=3,
                linewidth=1.8,
                markersize=5,
                label=STRATEGY_LABELS[strategy],
            )
        ax.set_title(f"{benchmark.capitalize()} benchmark")
        ax.set_xlabel("Evaluation-attempt budget")
        ax.set_xticks(BUDGETS)
        ax.set_yscale("log")
        ax.set_ylim(0.1, 20)
        ax.grid(axis="x", visible=False)
    runtime_axes[0].set_ylabel("Mean recorded runtime per trial (seconds, log scale)")
    runtime_axes[1].tick_params(axis="y", labelleft=True)
    handles, labels = runtime_axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.925), ncol=4, frameon=False)

    workflow_counts, scoring_counts = [], []
    for strategy in STRATEGY_ORDER:
        records = [
            record
            for (benchmark, budget, record_strategy, _seed), record in data.metrics_by_key.items()
            if record_strategy == strategy
        ]
        workflow_counts.append(sum(int(record.get("workflow_convergence_warning_count", 0)) for record in records))
        scoring_counts.append(sum(int(record.get("scoring_convergence_warning_count", 0)) for record in records))
    x = np.arange(len(STRATEGY_ORDER))
    for ax, values, title in zip(
        warning_axes,
        (workflow_counts, scoring_counts),
        ("Adaptive workflow fits", "Final holdout scoring fits"),
        strict=True,
    ):
        bars = ax.bar(
            x,
            values,
            width=0.58,
            color=[STRATEGY_COLORS[strategy] for strategy in STRATEGY_ORDER],
        )
        for bar, value in zip(bars, values, strict=True):
            ax.annotate(
                f"{value:,}",
                (bar.get_x() + bar.get_width() / 2, value),
                xytext=(0, 4),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8,
            )
        ax.set_xticks(x, [STRATEGY_LABELS[strategy] for strategy in STRATEGY_ORDER])
        ax.set_title(title)
        ax.set_ylabel("Warnings across 180 trials")
        ax.set_ylim(0, max(values, default=0) * 1.18)
        ax.grid(axis="x", visible=False)

    total_warnings = sum(int(item.get("convergence_warning_count", 0)) for item in data.metrics_by_key.values())
    workflow_warnings = sum(int(item.get("workflow_convergence_warning_count", 0)) for item in data.metrics_by_key.values())
    scoring_warnings = sum(int(item.get("scoring_convergence_warning_count", 0)) for item in data.metrics_by_key.values())
    fig.suptitle("Computational cost and convergence diagnostics", y=0.985)
    fig.text(
        0.5,
        0.025,
        f"Study total: {total_warnings:,} warnings ({workflow_warnings:,} adaptive-fit; {scoring_warnings:,} holdout-scoring). "
        "A convergence warning means a fitted hyperparameter approached a configured bound; it does not by itself invalidate a trial.",
        ha="center",
        fontsize=8,
        wrap=True,
    )
    fig.subplots_adjust(top=0.82, bottom=0.12, left=0.09, right=0.97, hspace=0.48, wspace=0.30)
    return export_figure(fig, output_dir, "computational_efficiency")


def plot_evaluation_efficiency(data: Any, output_dir: Path) -> list[Path]:
    """Show primary error against actual evaluation attempts, retaining seed points."""
    apply_style()
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.8), sharey=True)
    for ax, benchmark in zip(axes, ("linear", "nonlinear"), strict=True):
        for strategy in STRATEGY_ORDER:
            for budget in BUDGETS:
                selected = select_trials(data.trials, benchmark=benchmark, budget=budget, strategy=strategy)
                valid = [row for row in selected if row["common_boundary_error"] is not None]
                ax.scatter(
                    [row["evaluation_attempts"] for row in valid],
                    [row["common_boundary_error"] for row in valid],
                    s=14,
                    alpha=0.28,
                    color=STRATEGY_COLORS[strategy],
                    edgecolors="none",
                )
                summary = summarize([row["common_boundary_error"] for row in selected])
                if summary.mean is not None:
                    ax.errorbar(
                        [budget],
                        [summary.mean],
                        yerr=[summary.sample_sd or 0.0],
                        color=STRATEGY_COLORS[strategy],
                        marker="o",
                        markersize=5,
                        capsize=2,
                        linestyle="none",
                    )
        ax.set_title(benchmark.capitalize())
        ax.set_xlabel("Actual evaluation attempts used")
        ax.set_xticks(BUDGETS)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Common boundary error (mean ± sample SD; lower is better)")
    from matplotlib.lines import Line2D

    handles = [Line2D([0], [0], color=STRATEGY_COLORS[s], marker="o", label=STRATEGY_LABELS[s]) for s in STRATEGY_ORDER]
    axes[1].legend(handles=handles, frameon=False, loc="upper right")
    fig.suptitle("Boundary error at observed evaluation cost", y=1.02)
    fig.text(
        0.5,
        -0.025,
        "Dots are paired seed trials; larger symbols show mean ± SD. Each trial used its full configured attempt budget. No error-per-run score is introduced.",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout()
    return export_figure(fig, output_dir, "evaluation_efficiency")
