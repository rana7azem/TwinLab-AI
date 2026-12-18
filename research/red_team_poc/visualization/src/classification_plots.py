"""Holdout classification summaries and reconstructed confusion matrices."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from .aggregation import class_recall_values, metric_values, summarize
from .plot_style import (
    BUDGETS,
    CLASS_LABELS,
    CLASS_ORDER,
    STRATEGY_COLORS,
    STRATEGY_LABELS,
    STRATEGY_ORDER,
    apply_style,
    export_figure,
)


def plot_classification_performance(data: Any, output_dir: Path) -> list[Path]:
    panels = (
        ("macro_f1", "Macro-F1", False),
        ("balanced_accuracy", "Balanced accuracy", False),
        ("SAFE", "SAFE recall", True),
        ("WARNING", "WARNING recall", True),
        ("FAILURE", "FAILURE recall", True),
    )
    apply_style()
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.7), sharex=True, sharey=True)
    axes = axes.flatten()
    for ax, (metric, title, per_class) in zip(axes, panels, strict=False):
        for strategy in STRATEGY_ORDER:
            for benchmark, linestyle, marker in (("linear", "-", "o"), ("nonlinear", "--", "s")):
                grouped_means, grouped_sd = [], []
                for budget in BUDGETS:
                    selected = (
                        class_recall_values(data.metrics_by_key, benchmark, budget, strategy, metric)
                        if per_class
                        else metric_values(data.trials, benchmark, budget, strategy, metric)
                    )
                    summary = summarize(selected)
                    grouped_means.append(np.nan if summary.mean is None else summary.mean)
                    grouped_sd.append(0.0 if summary.sample_sd is None else summary.sample_sd)
                ax.errorbar(
                    BUDGETS,
                    grouped_means,
                    yerr=grouped_sd,
                    color=STRATEGY_COLORS[strategy],
                    linestyle=linestyle,
                    marker=marker,
                    capsize=2,
                    linewidth=1.5,
                    label=f"{STRATEGY_LABELS[strategy]} · {benchmark}",
                )
        ax.set_title(title)
        ax.set_ylim(0, 1.04)
        ax.set_xticks(BUDGETS)
        ax.set_xlabel("Evaluation-attempt budget")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Holdout metric (mean ± sample SD across seeds)")
    axes[3].set_ylabel("Holdout metric (mean ± sample SD across seeds)")
    axes[-1].axis("off")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.005))
    fig.suptitle("Synthetic reference-holdout classification diagnostics", y=1.01)
    fig.text(
        0.5,
        -0.045,
        "Secondary metrics from the fixed 31×31 synthetic reference holdout; classification metrics do not determine a winning search strategy.",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.06, 1, 0.98))
    return export_figure(fig, output_dir, "classification_performance")


def plot_confusion_matrices(matrices: dict[tuple[str, int, str], np.ndarray], output_dir: Path) -> list[Path]:
    """Plot row-normalized matrices reconstructed from frozen study configurations."""
    apply_style()
    rows = [(benchmark, budget) for benchmark in ("linear", "nonlinear") for budget in BUDGETS]
    fig, axes = plt.subplots(6, 4, figsize=(15, 20), sharex=True, sharey=True)
    image = None
    for row_index, (benchmark, budget) in enumerate(rows):
        for col_index, strategy in enumerate(STRATEGY_ORDER):
            ax = axes[row_index, col_index]
            counts = matrices[(benchmark, budget, strategy)].astype(float)
            row_totals = counts.sum(axis=1, keepdims=True)
            normalized = np.divide(counts, row_totals, out=np.zeros_like(counts), where=row_totals != 0)
            image = ax.imshow(normalized, cmap="Blues", vmin=0, vmax=1, aspect="equal")
            for r in range(3):
                for c in range(3):
                    color = "white" if normalized[r, c] >= 0.56 else "#202020"
                    ax.text(c, r, f"{normalized[r, c]:.1%}\n(n={int(counts[r,c])})", ha="center", va="center", fontsize=6.5, color=color)
            ax.set_title(f"{STRATEGY_LABELS[strategy]}" if row_index == 0 else "")
            if col_index == 0:
                ax.set_ylabel(f"{benchmark.capitalize()} · budget {budget}\nActual class")
            if row_index == len(rows) - 1:
                ax.set_xticks(range(3), [CLASS_LABELS[x] for x in CLASS_ORDER], rotation=25, ha="right")
                ax.set_xlabel("Reconstructed predicted class")
            else:
                ax.set_xticks(range(3), [])
            if col_index > 0:
                ax.set_yticks(range(3), [])
            else:
                ax.set_yticks(range(3), [CLASS_LABELS[x] for x in CLASS_ORDER])
    if image is not None:
        # Reserve a dedicated axis for the colorbar; tight_layout cannot account
        # for a colorbar spanning this many subplots.
        fig.subplots_adjust(left=0.08, right=0.89, top=0.97, bottom=0.09, hspace=0.32, wspace=0.18)
        colorbar_ax = fig.add_axes((0.92, 0.3, 0.015, 0.4))
        fig.colorbar(image, cax=colorbar_ax, label="Row-normalized proportion")
    fig.suptitle("Reconstructed synthetic holdout confusion matrices", y=0.995)
    fig.text(
        0.5,
        0.005,
        "Predictions replayed from saved trial observations using the recorded GPC version, seed, reference, and 31×31 holdout. Counts pool 30 seed fits (n=28,830 holdout predictions per panel). Grid rows reuse a deterministic search trajectory; they are not 30 independent Grid searches.",
        ha="center",
        fontsize=8,
        wrap=True,
    )
    return export_figure(fig, output_dir, "classification_confusion_matrices_reconstructed")
