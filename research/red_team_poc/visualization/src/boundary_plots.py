"""Primary common-estimator and separate native-estimator figures."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from .aggregation import metric_values, summarize
from .plot_style import (
    BUDGETS,
    STRATEGY_COLORS,
    STRATEGY_LABELS,
    STRATEGY_ORDER,
    apply_style,
    export_figure,
)


def plot_boundary_error(data: Any, output_dir: Path, metric: str, *, native: bool = False) -> list[Path]:
    """Plot mean ± seed SD with valid n; native and common metrics stay separate."""
    if metric not in {"common_boundary_error", "native_boundary_error"}:
        raise ValueError(f"unsupported boundary metric: {metric}")
    apply_style()
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.7), sharey=True)
    for ax, benchmark in zip(axes, ("linear", "nonlinear"), strict=True):
        for strategy in STRATEGY_ORDER:
            values = []
            means, errors, valid = [], [], []
            expected_n = 0
            for budget in BUDGETS:
                current = metric_values(data.trials, benchmark, budget, strategy, metric)
                expected_n = max(expected_n, len(current))
                summary = summarize(current)
                values.append(summary)
                means.append(np.nan if summary.mean is None else summary.mean)
                errors.append(0.0 if summary.sample_sd is None else summary.sample_sd)
                valid.append(summary.n_valid)
            ax.errorbar(
                BUDGETS,
                means,
                yerr=errors,
                color=STRATEGY_COLORS[strategy],
                marker="o",
                linewidth=1.8,
                capsize=3,
                label=STRATEGY_LABELS[strategy],
            )
            for budget, summary in zip(BUDGETS, values, strict=True):
                if summary.mean is not None and summary.n_valid < expected_n:
                    ax.annotate(
                        f"n={summary.n_valid}",
                        (budget, summary.mean),
                        xytext=(0, 8),
                        textcoords="offset points",
                        ha="center",
                        fontsize=7,
                        color=STRATEGY_COLORS[strategy],
                    )
        ax.set_title(benchmark.capitalize())
        ax.set_xticks(BUDGETS)
        ax.set_xlabel("Evaluation-attempt budget")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Mean symmetric nearest-point distance\n(normalized parameter coordinates; lower is better)")
    axes[1].legend(frameon=False, loc="upper right")
    if native:
        title = "Native workflow boundary estimates"
        caption = "Separate secondary score lane; it is not the common observation-only estimator. Error bars show sample SD across valid seeds."
        stem = "boundary_error_native"
    else:
        title = "Common observation-only boundary estimate"
        caption = "Primary study score. Error bars show sample SD; n=30 unless a smaller valid count is labeled. Undefined errors remain unavailable."
        stem = "boundary_error_common"
    fig.suptitle(title, y=1.02)
    fig.text(0.5, -0.025, caption, ha="center", va="top", fontsize=8, wrap=True)
    fig.tight_layout()
    return export_figure(fig, output_dir, stem)


def plot_boundary_discovery(data: Any, output_dir: Path) -> list[Path]:
    """Show common-estimator two-transition discovery and valid/missing scores."""
    apply_style()
    fig, axes = plt.subplots(2, 2, figsize=(12.4, 8.2))
    for row_index, benchmark in enumerate(("linear", "nonlinear")):
        rate_ax, count_ax = axes[row_index]
        for strategy in STRATEGY_ORDER:
            rates, counts = [], []
            for budget in BUDGETS:
                records = [
                    data.metrics_by_key[(benchmark, budget, strategy, seed)]
                    for seed in data.manifest["seeds"]
                ]
                discovered = [
                    record.get("common_transition_discovery", {}).get("both_transitions_discovered")
                    for record in records
                ]
                valid = [value for value in discovered if isinstance(value, bool)]
                rates.append(sum(valid) / len(valid) if valid else np.nan)
                counts.append((sum(record.get("common_boundary_error") is not None for record in records),
                               sum(record.get("common_boundary_error") is None for record in records)))
            rate_ax.plot(
                BUDGETS,
                rates,
                marker="o",
                linewidth=1.8,
                color=STRATEGY_COLORS[strategy],
                label=STRATEGY_LABELS[strategy],
            )
            for x, y in zip(BUDGETS, rates, strict=True):
                if not np.isnan(y):
                    rate_ax.annotate(f"{y:.0%}", (x, y), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=7)
            # Unavailable error counts are discrete counts among the 30 paired seeds.
            offsets = {name: (i - 1.5) * 0.18 for i, name in enumerate(STRATEGY_ORDER)}
            unavailable = [pair[1] for pair in counts]
            count_ax.bar(
                [b + offsets[strategy] for b in BUDGETS],
                unavailable,
                width=0.17,
                color=STRATEGY_COLORS[strategy],
                label=STRATEGY_LABELS[strategy],
            )
            for x, n_missing, pair in zip(BUDGETS, unavailable, counts, strict=True):
                if n_missing:
                    count_ax.text(x + offsets[strategy], n_missing + 0.25, f"{pair[0]} valid / {n_missing} n/a", rotation=90, ha="center", va="bottom", fontsize=6)
        rate_ax.set_title(f"{benchmark.capitalize()}: both common transitions discovered")
        rate_ax.set_ylim(-0.04, 1.16)
        rate_ax.set_xticks(BUDGETS)
        rate_ax.set_xlabel("Evaluation-attempt budget")
        rate_ax.set_ylabel("Discovery rate (proportion of seeds)")
        rate_ax.legend(frameon=False, ncol=2, loc="lower right")
        count_ax.set_title(f"{benchmark.capitalize()}: common boundary measurement availability")
        count_ax.set_xticks(BUDGETS)
        count_ax.set_xlabel("Evaluation-attempt budget")
        count_ax.set_ylabel("Unavailable common errors (of 30 seeds)")
        count_ax.set_ylim(0, 5)
        count_ax.legend(frameon=False, ncol=2, loc="upper left")
    fig.suptitle("Boundary discovery and missing measurements", y=1.01)
    fig.text(
        0.5,
        -0.005,
        "Availability bars count trials with a defined common boundary error. Nonlinear Random, budget 20 includes one missing SAFE/WARNING transition; no value is imputed.",
        ha="center",
        va="top",
        fontsize=8,
        wrap=True,
    )
    fig.tight_layout()
    return export_figure(fig, output_dir, "boundary_discovery")
