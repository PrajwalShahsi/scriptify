"""Generate 2 high-DPI charts for Scriptify Capstone Phase-1 Presentation."""
from __future__ import annotations
import sys
from pathlib import Path

REPORT_DEPS = Path(r"C:\scriptify_cache\report_deps")
if REPORT_DEPS.exists() and str(REPORT_DEPS) not in sys.path:
    sys.path.insert(0, str(REPORT_DEPS))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

CHARTS_DIR = Path(__file__).resolve().parent / "charts"
CHARTS_DIR.mkdir(parents=True, exist_ok=True)

# Kiln Shelf palette
BG      = "#FAF9F6"
WHITE   = "#FFFFFF"
COBALT  = "#14348F"
INK     = "#111827"
SLATE   = "#94A3B8"
GRAY    = "#374151"
GREEN   = "#166534"
AMBER   = "#B45309"


def chart_d2_offline():
    """Slide 15: Horizontal grouped bar — 5-Fold CV BalAcc & F1 (N=195)."""
    models = [
        "Rule:\nAlwaysEnrich",
        "Rule:\nConfThreshold",
        "HistGradient\nBoosting",
        "Random\nForest",
        "Logistic\nRegression",
    ]
    bal_acc = [0.5000, 0.6515, 0.8091, 0.8515, 0.8515]
    f1      = [0.9167, 0.5351, 0.9154, 0.9313, 0.9313]

    fig, ax = plt.subplots(figsize=(10, 5.2), facecolor=BG)
    ax.set_facecolor(BG)

    y = np.arange(len(models))
    h = 0.35

    bars_ba = ax.barh(y + h/2, bal_acc, h, label="Balanced Accuracy", color=COBALT, edgecolor=COBALT, linewidth=0.5)
    bars_f1 = ax.barh(y - h/2, f1, h, label="F1-Score", color=SLATE, edgecolor=GRAY, linewidth=0.5)

    for bar, val in zip(bars_ba, bal_acc):
        fontw = "bold" if val >= 0.8 else "normal"
        ax.text(val + 0.012, bar.get_y() + bar.get_height()/2, f"{val:.4f}",
                va="center", ha="left", fontsize=12, fontweight=fontw, color=INK, fontfamily="Segoe UI")
    for bar, val in zip(bars_f1, f1):
        fontw = "bold" if val >= 0.9 else "normal"
        ax.text(val + 0.012, bar.get_y() + bar.get_height()/2, f"{val:.4f}",
                va="center", ha="left", fontsize=12, fontweight=fontw, color=INK, fontfamily="Segoe UI")

    ax.set_yticks(y)
    ax.set_yticklabels(models, fontsize=12, fontfamily="Segoe UI", color=INK)
    ax.set_xlim(0, 1.12)
    ax.set_xlabel("Score", fontsize=13, fontfamily="Segoe UI", color=INK)
    ax.set_title("Phase D2: 5-Fold Stratified CV on Clean DEV Cohort (N = 195)",
                 fontsize=15, fontweight="bold", fontfamily="Segoe UI", color=INK, pad=14)
    # Legend above plot area
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.02), ncol=2, frameon=False,
              fontsize=12, prop={"family": "Segoe UI"})
    ax.xaxis.set_major_locator(mticker.MultipleLocator(0.2))
    ax.grid(axis="x", alpha=0.25, color=SLATE)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(SLATE)
    ax.spines["bottom"].set_color(SLATE)
    ax.tick_params(colors=GRAY, labelsize=11)

    fig.tight_layout(pad=1.2)
    out = CHARTS_DIR / "chart_d2_offline.png"
    fig.savefig(str(out), dpi=300, facecolor=BG, bbox_inches="tight")
    plt.close(fig)
    print(f"[CHART] {out.name}: {out.stat().st_size:,} bytes")


def chart_d3_ablation():
    """Slide 16: 2-panel — Wikidata Lookups + SKIP Specificity (N=30, 90 runs)."""
    arms = ["Arm A\nAlways Enrich", "Arm B\nConf. Threshold", "Arm C\nScriptify\nVKOS Gate"]
    lookups   = [30, 11, 10]
    skip_spec = [0.0, 73.3, 93.3]
    colors_lu = [SLATE, GRAY, COBALT]
    colors_sp = [SLATE, GRAY, COBALT]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5.0), facecolor=BG)

    # Left panel: Wikidata Detail Lookups
    ax1.set_facecolor(BG)
    bars1 = ax1.bar(arms, lookups, color=colors_lu, edgecolor=INK, linewidth=0.6, width=0.55)
    for bar, val in zip(bars1, lookups):
        ax1.text(bar.get_x() + bar.get_width()/2, val + 0.6, str(val),
                 ha="center", va="bottom", fontsize=12, fontweight="bold", color=INK, fontfamily="Segoe UI")
    # Callout — arrow ends cleanly ABOVE the "10" bar label
    ax1.annotate("−66.7%", xy=(2, 13.5), xytext=(2, 26),
                 fontsize=14, fontweight="bold", color=GREEN, fontfamily="Segoe UI",
                 ha="center", va="bottom",
                 arrowprops=dict(arrowstyle="->", color=GREEN, lw=2))
    ax1.set_ylabel("Wikidata Detail Lookups", fontsize=11, fontfamily="Segoe UI", color=INK)
    ax1.set_title("Wikidata Lookups Saved", fontsize=12, fontweight="bold", fontfamily="Segoe UI", color=INK, pad=12)
    ax1.set_ylim(0, 38)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.spines["left"].set_color(SLATE)
    ax1.spines["bottom"].set_color(SLATE)
    ax1.tick_params(colors=GRAY, labelsize=9)
    ax1.grid(axis="y", alpha=0.2, color=SLATE)

    # Right panel: SKIP Specificity
    ax2.set_facecolor(BG)
    bars2 = ax2.bar(arms, skip_spec, color=colors_sp, edgecolor=INK, linewidth=0.6, width=0.55)
    for bar, val in zip(bars2, skip_spec):
        label = f"{val:.1f}%"
        ax2.text(bar.get_x() + bar.get_width()/2, val + 1.5, label,
                 ha="center", va="bottom", fontsize=12, fontweight="bold", color=INK, fontfamily="Segoe UI")
    # Badge cleanly above Arm C bar
    ax2.annotate("14 / 15 SKIP", xy=(2, 105), xytext=(2, 117),
                 fontsize=12, fontweight="bold", color=GREEN, fontfamily="Segoe UI",
                 ha="center", va="bottom",
                 arrowprops=dict(arrowstyle="->", color=GREEN, lw=2))
    ax2.set_ylabel("SKIP Specificity (%)", fontsize=11, fontfamily="Segoe UI", color=INK)
    ax2.set_title("SKIP Specificity", fontsize=12, fontweight="bold", fontfamily="Segoe UI", color=INK, pad=12)
    ax2.set_ylim(0, 130)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.spines["left"].set_color(SLATE)
    ax2.spines["bottom"].set_color(SLATE)
    ax2.tick_params(colors=GRAY, labelsize=9)
    ax2.grid(axis="y", alpha=0.2, color=SLATE)

    fig.suptitle("Phase D3: Live RTX 3060 Three-Arm Ablation (N = 30, 90 GPU Runs, 0 Fallbacks)",
                 fontsize=13, fontweight="bold", fontfamily="Segoe UI", color=INK, y=0.99)
    fig.tight_layout(pad=1.5, rect=[0, 0, 1, 0.94])
    out = CHARTS_DIR / "chart_d3_ablation.png"
    fig.savefig(str(out), dpi=300, facecolor=BG, bbox_inches="tight")
    plt.close(fig)
    print(f"[CHART] {out.name}: {out.stat().st_size:,} bytes")


if __name__ == "__main__":
    chart_d2_offline()
    chart_d3_ablation()
    print("[CHARTS DONE]")
