#!/usr/bin/env python3
"""
05_plot_figures.py — Render 300 DPI publication-ready figures for 008.

Outputs:
- audited_outputs/figures/fig1_synergy_vs_augmentation.png
- audited_outputs/figures/fig2_contour_funnel.png
- audited_outputs/figures/fig3_nace_ai_adoption_vs_synergy.png

Supports --demo mode to verify figure rendering before primary coding is finalized.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import List

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]


def build_demo_dataframe() -> pd.DataFrame:
    """Deterministic illustrative dataset strictly for layout verification (--demo)."""
    rng = np.random.default_rng(42)
    rows = []
    sectors = [("J", 45.0, "creative"), ("K", 28.0, "decision"), ("Q", 18.0, "decision"), ("M", 25.0, "decision"), ("R", 14.0, "creative")]
    for i in range(18):
        nace, adopt, ttype = sectors[i % len(sectors)]
        base_syn = 0.25 if ttype == "creative" else -0.22
        rows.append(
            {
                "study_id": f"DEMO_{i+1:02d}",
                "task_type": ttype,
                "nace_code": nace,
                "g_synergy": float(base_syn + rng.normal(0, 0.16)),
                "var_synergy": float(rng.uniform(0.01, 0.06)),
                "g_augmentation": float(base_syn + 0.35 + rng.normal(0, 0.18)),
                "var_augmentation": float(rng.uniform(0.01, 0.06)),
                "ai_adoption_pct": float(adopt + rng.normal(0, 3.0)),
            }
        )
    return pd.DataFrame(rows)


def plot_fig1_synergy_vs_augmentation(df: pd.DataFrame, out_path: Path, is_demo: bool = False) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 4.6), dpi=300)
    task_groups = sorted(df["task_type"].dropna().unique()) if "task_type" in df.columns else ["all"]
    y_positions = np.arange(len(task_groups))

    syn_means, syn_errs, aug_means, aug_errs = [], [], [], []
    for tg in task_groups:
        sub = df[df["task_type"] == tg] if "task_type" in df.columns else df
        syn_means.append(sub["g_synergy"].mean())
        syn_errs.append(1.96 * sub["g_synergy"].std(ddof=1) / max(np.sqrt(len(sub)), 1) if len(sub) > 1 else 0.0)
        aug_means.append(sub["g_augmentation"].mean())
        aug_errs.append(1.96 * sub["g_augmentation"].std(ddof=1) / max(np.sqrt(len(sub)), 1) if len(sub) > 1 else 0.0)

    offset = 0.14
    ax.errorbar(syn_means, y_positions + offset, xerr=syn_errs, fmt="o", color="#1f4e79", capsize=4, label="Synergy (Human+AI vs. Best Standalone)")
    ax.errorbar(aug_means, y_positions - offset, xerr=aug_errs, fmt="s", color="#c0504d", capsize=4, label="Augmentation (Human+AI vs. Human Only)")
    ax.axvline(0, color="#444444", linestyle="--", linewidth=1.0)
    ax.set_yticks(y_positions)
    ax.set_yticklabels([t.replace("_", " ").title() for t in task_groups])
    ax.set_xlabel("Hedges' g (mean ± 95% CI)")
    title = "Human–AI Synergy vs. Augmentation by Task Type"
    if is_demo:
        title += " [DEMO]"
    ax.set_title(title)
    ax.legend(frameon=False, loc="best")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_fig2_contour_funnel(df: pd.DataFrame, out_path: Path, is_demo: bool = False) -> None:
    fig, ax = plt.subplots(figsize=(6.8, 4.8), dpi=300)
    se = np.sqrt(df["var_synergy"].clip(lower=1e-6))
    center = float(df["g_synergy"].mean())
    max_se = float(max(se.max() * 1.15, 0.25))
    y_grid = np.linspace(0, max_se, 200)

    # Shaded significance contours around zero (p < 0.01, p < 0.05, p < 0.10)
    ax.fill_betweenx(y_grid, -2.576 * y_grid, 2.576 * y_grid, color="#f0f0f0", label="p > 0.01")
    ax.fill_betweenx(y_grid, -1.96 * y_grid, 1.96 * y_grid, color="#d9d9d9", label="p > 0.05")
    ax.fill_betweenx(y_grid, -1.645 * y_grid, 1.645 * y_grid, color="#bdbdbd", label="p > 0.10")

    ax.scatter(df["g_synergy"], se, color="#1f4e79", edgecolor="white", linewidth=0.5, s=42, zorder=4)
    ax.axvline(center, color="#c0504d", linestyle="--", linewidth=1.1, label=f"Mean g = {center:.2f}")
    ax.invert_yaxis()
    ax.set_xlabel("Synergy Effect Size (Hedges' g)")
    ax.set_ylabel("Standard Error")
    title = "Contour-Enhanced Funnel Plot (Synergy)"
    if is_demo:
        title += " [DEMO]"
    ax.set_title(title)
    ax.legend(frameon=False, loc="upper right", fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_fig3_nace_vs_synergy(df: pd.DataFrame, out_path: Path, is_demo: bool = False) -> None:
    fig, ax = plt.subplots(figsize=(7.0, 4.6), dpi=300)
    plot_df = df.dropna(subset=["ai_adoption_pct", "g_synergy"]).copy()
    if "nace_code" in plot_df.columns:
        plot_df = plot_df[plot_df["nace_code"] != "UNASSIGNED"]

    if not plot_df.empty:
        weights = 1.0 / plot_df["var_synergy"].clip(lower=1e-4)
        sizes = 30 + 220 * (weights / weights.max())
        colors = ["#1f4e79" if t == "creative" else "#c0504d" for t in plot_df.get("task_type", ["decision"] * len(plot_df))]
        ax.scatter(plot_df["ai_adoption_pct"], plot_df["g_synergy"], s=sizes, c=colors, alpha=0.8, edgecolor="white")
        for nace, grp in plot_df.groupby("nace_code"):
            ax.annotate(str(nace), (grp["ai_adoption_pct"].mean(), grp["g_synergy"].mean()), fontsize=8, fontweight="bold")
    ax.axhline(0, color="#444444", linestyle="--", linewidth=1.0)
    ax.set_xlabel("Eurostat Enterprise AI Adoption Rate (%, isoc_eb_ain2)")
    ax.set_ylabel("Synergy Effect Size (Hedges' g)")
    title = "NACE Rev. 2 Enterprise AI Adoption vs. Human–AI Synergy"
    if is_demo:
        title += " [DEMO]"
    ax.set_title(title)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render 300 DPI figures for 008.")
    parser.add_argument("--input", type=Path, default=REPO_ROOT / "data" / "processed" / "effect_sizes_merged.csv")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT / "audited_outputs" / "figures")
    parser.add_argument("--demo", action="store_true", help="Render layout verification plots from deterministic demo data.")
    args = parser.parse_args(argv)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.demo:
        df = build_demo_dataframe()
        is_demo = True
    else:
        if not args.input.exists():
            raise FileNotFoundError(f"Merged effect size file not found: {args.input}. Use --demo for layout preview.")
        df = pd.read_csv(args.input)
        is_demo = False

    plot_fig1_synergy_vs_augmentation(df, args.output_dir / "fig1_synergy_vs_augmentation.png", is_demo=is_demo)
    plot_fig2_contour_funnel(df, args.output_dir / "fig2_contour_funnel.png", is_demo=is_demo)
    plot_fig3_nace_vs_synergy(df, args.output_dir / "fig3_nace_ai_adoption_vs_synergy.png", is_demo=is_demo)

    print(f"Saved 3 figures (300 DPI, demo={is_demo}) -> {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
