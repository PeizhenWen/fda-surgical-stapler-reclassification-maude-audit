#!/usr/bin/env python3
"""Generate final publication-grade vector Figure 1 for Article 58 :
Reporting Discontinuity & Matched Common-Window Count Decomposition around FDA 2019 ASR Termination
and 2021 Class I-to-II Surgical Stapler Reclassification (86 FR 56195).
Zero causal operative-harm reduction labels; zero background gridlines; Type 3 = 0; font >= 7pt.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["pdf.fonttype"] = 42
plt.rcParams["ps.fonttype"] = 42
plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["axes.grid"] = False
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False

CODE_DIR = Path(__file__).resolve().parent
WORK_DIR = CODE_DIR.parent
RES_DIR = WORK_DIR / "03_results"
FIG_DIR = WORK_DIR / "04_figures"
PREV_DIR = FIG_DIR / "previews"
PREV_DIR.mkdir(parents=True, exist_ok=True)


def main():
    panel = pd.read_csv(RES_DIR / "p12_did_quarterly_panel.csv")
    mw = json.loads((RES_DIR / "matched_window_and_perm.json").read_text())["matched_common_window"]["impl_cut_2023Q1"]

    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.5), dpi=300, gridspec_kw={"width_ratios": [1.35, 1.0]})
    plt.subplots_adjust(wspace=0.28, left=0.06, right=0.98, top=0.84, bottom=0.17)

    # Panel A: Quarterly Conditional Harm-Report Share (DOE, 2012Q1-2026Q3)
    ax = axes[0]
    p_tr = panel[(panel["spec"] == "primary_doe_stap_vs_lflfzp") & (panel["treat"] == 1)].sort_values("quarter")
    p_ct = panel[(panel["spec"] == "primary_doe_stap_vs_lflfzp") & (panel["treat"] == 0)].sort_values("quarter")
    qs = p_tr["quarter"].tolist()
    x = np.arange(len(qs))

    q_asr = qs.index("2019Q3")
    q_rule = qs.index("2021Q4")
    q_impl = qs.index("2023Q1")

    ax.axvspan(0, q_asr - 0.5, color="#F2F4F4", alpha=0.8, zorder=0)
    ax.axvspan(q_impl - 0.5, len(qs) - 0.5, color="#EBF5FB", alpha=0.65, zorder=0)
    ax.axvline(q_asr - 0.5, color="#566573", linestyle="--", linewidth=1.0)
    ax.axvline(q_rule - 0.5, color="#7D3C98", linestyle=":", linewidth=1.0)
    ax.axvline(q_impl - 0.5, color="#1B4F72", linestyle="-.", linewidth=1.1)

    ax.plot(x, p_tr["harm_pct"].values, "-", color="#B03A2E", linewidth=1.8, label="Surgical staplers (GDW + GAG)")
    ax.plot(x, p_ct["harm_pct"].values, "-", color="#1F618D", linewidth=1.6, label="Concurrent controls (LFL + FZP)")

    ticks = [i for i, q in enumerate(qs) if q.endswith("Q1") and int(q[:4]) % 2 == 0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([qs[i] for i in ticks], fontsize=7.5, rotation=25)
    ax.set_ylim(0, 44)
    ax.set_ylabel("Conditional Harm-Report Share (% of MDRs)", fontsize=8.5)
    ax.set_xlabel("Clinical Event Quarter (FDA MAUDE Date of Event)", fontsize=8.5)
    ax.set_title("A. Dual-Era Conditional Harm-Report Share Trajectory", fontsize=9.5, fontweight="bold", loc="left", pad=8)
    ax.tick_params(axis="y", labelsize=8)

    ax.text(q_asr - 14.5, 40.2, "Pre-ASR Era\n(Hidden Malf.)", fontsize=7.2, color="#566573", ha="center")
    ax.text(q_asr + 0.8, 40.2, "Post-ASR\nFull Reporting", fontsize=7.2, color="#2C3E50", ha="left")
    ax.text(q_impl + 0.8, 40.2, "Full Class II\n(2023Q1+)", fontsize=7.2, color="#1B4F72", ha="left", fontweight="bold")
    ax.text(q_impl + 0.6, 26.2,
            "Post-ASR Paired-Qtr DiD:\nShare Δ = −6.19 pp\n(−8.01 to −4.37, P < 0.0001)\nGeom. Harm IRR = 0.802\n(P = 0.0075; FZP/Rec null)",
            fontsize=6.7, zorder=5,
            bbox=dict(boxstyle="round,pad=0.30", facecolor="white", edgecolor="#BDC3C7", lw=0.75))
    ax.legend(loc="lower left", frameon=False, fontsize=7.5)

    # Panel B: Matched Common-Window (2019Q3-2022Q4 vs 2023Q1-2026Q3) Count & Cross-Code Migration Decomposition
    ax = axes[1]
    groups = [
        ("GDW\nHarm", mw["series"]["GDW_ONLY"]["pct_change_qtr_harm"], "#B03A2E"),
        ("GDW\nMalf.", mw["series"]["GDW_ONLY"]["pct_change_qtr_malf"], "#E67E22"),
        ("Controls\nHarm", mw["series"]["CTRL_LFL_FZP"]["pct_change_qtr_harm"], "#1F618D"),
        ("Controls\nMalf.", mw["series"]["CTRL_LFL_FZP"]["pct_change_qtr_malf"], "#5DADE2"),
        ("GAG\nHarm", mw["series"]["GAG_ONLY"]["pct_change_qtr_harm"], "#7D3C98"),
        ("GAG\nMalf.", mw["series"]["GAG_ONLY"]["pct_change_qtr_malf"], "#AF7AC5"),
    ]
    # Use log2 fold-change so -43.7% and +2403% (25.0x) sit cleanly on one readable scale!
    folds = [
        ("GDW Harm\n(631→355/q)", mw["series"]["GDW_ONLY"]["fold_qtr_harm"], "#B03A2E"),
        ("GDW Malf.\n(2,530→2,736/q)", mw["series"]["GDW_ONLY"]["fold_qtr_malf"], "#D35400"),
        ("Ctrl Harm\n(67→49/q)", mw["series"]["CTRL_LFL_FZP"]["fold_qtr_harm"], "#1F618D"),
        ("Ctrl Malf.\n(1,122→1,404/q)", mw["series"]["CTRL_LFL_FZP"]["fold_qtr_malf"], "#5499C7"),
        ("GAG Harm\n(3.7→29.5/q)", mw["series"]["GAG_ONLY"]["fold_qtr_harm"], "#7D3C98"),
        ("GAG Malf.\n(8.3→207.5/q)", mw["series"]["GAG_ONLY"]["fold_qtr_malf"], "#8E44AD"),
    ]
    yp = np.arange(len(folds))[::-1]
    vals = [np.log2(f[1]) for f in folds]
    ax.axvline(0.0, color="#444444", linewidth=1.0)
    for i, (lbl, fd, col) in enumerate(folds):
        v = np.log2(fd)
        ax.barh(yp[i], v, height=0.58, color=col, alpha=0.88, edgecolor="#1C2833", linewidth=0.5)
        if v >= 0:
            ax.text(v + 0.14, yp[i], f"{fd:.2f}×", va="center", ha="left", fontsize=7.6, fontweight="bold", color="#1C2833")
        else:
            ax.text(v - 0.14, yp[i], f"{fd:.2f}× ({(fd-1)*100:+.0f}%)", va="center", ha="right", fontsize=7.4, fontweight="bold", color="#1C2833")
    ax.set_yticks(yp)
    ax.set_yticklabels([f[0] for f in folds], fontsize=7.4)
    ax.set_xlim(-2.6, 5.8)
    ax.set_xticks([-2, -1, 0, 1, 2, 3, 4, 5])
    ax.set_xticklabels(["0.25×", "0.5×", "1×", "2×", "4×", "8×", "16×", "32×"], fontsize=7.5)
    ax.set_xlabel("Quarterly Report Fold-Change (2023Q1–2026Q3 vs 2019Q3–2022Q4)", fontsize=8.0)
    ax.set_title("B. Matched-Window Count & GAG Migration", fontsize=9.5, fontweight="bold", loc="left", pad=8)

    fig.savefig(FIG_DIR / "Figure_1.pdf", bbox_inches="tight")
    fig.savefig(PREV_DIR / "Figure_1_v32.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    print("Saved A58 Figure_1.pdf & PNG")


if __name__ == "__main__":
    main()
