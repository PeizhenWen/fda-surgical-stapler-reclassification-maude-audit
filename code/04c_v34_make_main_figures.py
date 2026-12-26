#!/usr/bin/env python3
"""Generate v3.4 publication-grade vector Main Figures 1-3 for Article 58 (Drug Safety).
Unified Times New Roman, pdf.fonttype=42 (Type 3 = 0), zero background gridlines,
zero text overlap, incorporating sensitivity arbitration visual/labeling refinements (A58-09, A58-12, A58-14).
"""
from __future__ import annotations
import json, math, shutil
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter

plt.rcParams["pdf.fonttype"] = 42
plt.rcParams["ps.fonttype"] = 42
plt.rcParams["font.family"] = "serif"
plt.rcParams["font.serif"] = ["Times New Roman", "Times", "DejaVu Serif"]
plt.rcParams["mathtext.fontset"] = "stix"
plt.rcParams["axes.grid"] = False
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False
plt.rcParams["axes.edgecolor"] = "#222222"
plt.rcParams["axes.linewidth"] = 0.85

CODE_DIR = Path(__file__).resolve().parent
WORK_DIR = CODE_DIR.parent
ROOT_DIR = WORK_DIR.parent
RES_DIR = WORK_DIR / "03_results"
FIG_DIR = WORK_DIR / "04_figures"
PREV_DIR = FIG_DIR / "previews_v34"
MASTER_FIG = ROOT_DIR / "manuscript/Figure"
SUBMIT_DIR = WORK_DIR / "submit_Drug_Safety_20261225"
PREV_DIR.mkdir(parents=True, exist_ok=True)

M = json.loads((RES_DIR / "master_results.json").read_text())
MW = json.loads((RES_DIR / "v32_matched_window_and_perm.json").read_text())["matched_common_window"]["impl_cut_2023Q1"]
V34 = json.loads((RES_DIR / "v34_astra_sensitivity_audit.json").read_text())
PANEL = pd.read_csv(RES_DIR / "p12_did_quarterly_panel.csv")
LAG_DF = pd.read_csv(RES_DIR / "p12_trinational_pairs.csv")

C_NAVY = "#1B365D"
C_BLUE = "#0072B2"
C_VERM = "#C0392B"
C_ORANGE = "#D55E00"
C_TEAL = "#009E73"
C_AMBER = "#E69F00"
C_PURPLE = "#7D3C98"
C_SLATE = "#4A5568"
C_LIGHT = "#D5DBDB"


def fmt_p(p: float) -> str:
    if p < 0.0001:
        return "P<0.0001"
    if p < 0.001:
        return f"P={p:.4f}"
    if p < 0.01:
        return f"P={p:.3f}"
    return f"P={p:.2f}"


def fmt_num(x, _pos=None):
    if abs(x - round(x)) < 1e-6:
        return f"{int(round(x))}"
    return f"{x:g}"


def save_sync(fig, name: str):
    pdf_work = FIG_DIR / f"{name}_v34.pdf"
    png_prev = PREV_DIR / f"{name}_v34.png"
    fig.savefig(pdf_work, bbox_inches="tight", dpi=300)
    fig.savefig(png_prev, bbox_inches="tight", dpi=300)
    plt.close(fig)
    shutil.copy2(pdf_work, MASTER_FIG / f"{name}.pdf")
    shutil.copy2(pdf_work, SUBMIT_DIR / f"{name}.pdf")
    print(f"Saved & synced {name}.pdf ({pdf_work.stat().st_size:,} bytes) + 300 DPI PNG")


def make_figure_1():
    fig = plt.figure(figsize=(7.5, 6.8), dpi=300)
    ax1 = fig.add_axes([0.11, 0.535, 0.86, 0.325])
    ax2 = fig.add_axes([0.265, 0.072, 0.705, 0.335])

    p_tr = PANEL[(PANEL["spec"] == "primary_doe_stap_vs_lflfzp") & (PANEL["treat"] == 1)].sort_values("quarter")
    p_ct = PANEL[(PANEL["spec"] == "primary_doe_stap_vs_lflfzp") & (PANEL["treat"] == 0)].sort_values("quarter")
    qs = p_tr["quarter"].tolist()
    x = np.arange(len(qs))

    q_asr = qs.index("2019Q3")   # 30
    q_rule = qs.index("2021Q4")  # 39
    q_180 = qs.index("2022Q3")   # 42
    q_impl = qs.index("2023Q1")  # 44

    ax1.axvspan(-0.5, q_asr - 0.5, color="#F2F4F4", alpha=0.85, zorder=0)
    ax1.axvspan(q_impl - 0.5, len(qs) - 0.5, color="#EBF5FB", alpha=0.72, zorder=0)

    ax1.axvline(q_asr - 0.5, color="#566573", linestyle="--", linewidth=1.0, zorder=1)
    ax1.axvline(q_rule - 0.5, color=C_PURPLE, linestyle=":", linewidth=1.15, zorder=1)
    ax1.axvline(q_180 - 0.5, color=C_TEAL, linestyle=":", linewidth=1.05, zorder=1)
    ax1.axvline(q_impl - 0.5, color="#1B4F72", linestyle="-.", linewidth=1.15, zorder=1)

    ax1.plot(x, p_tr["harm_pct"].values, "-", color="#B03A2E", linewidth=1.85, label="Surgical staplers (GDW + GAG)", zorder=3)
    ax1.plot(x, p_ct["harm_pct"].values, "-", color="#1F618D", linewidth=1.65, label="Concurrent comparators (LFL + FZP)", zorder=3)

    ticks = [i for i, q in enumerate(qs) if q.endswith("Q1") and int(q[:4]) % 2 == 0]
    ax1.set_xticks(ticks)
    ax1.set_xticklabels([qs[i] for i in ticks], fontsize=8.0, rotation=22, ha="right")
    ax1.set_xlim(-0.8, len(qs) - 0.2)
    ax1.set_ylim(0, 48.0)
    ax1.set_yticks([0, 10, 20, 30, 40])
    ax1.tick_params(axis="y", labelsize=8.2)
    ax1.set_ylabel("Conditional Harm-Report Share (%)", fontsize=8.8)
    ax1.set_xlabel("Clinical Event Quarter (FDA MAUDE Date of Event)", fontsize=8.8)
    ax1.set_title("A  Dual-Era Conditional Harm-Report Share Trajectory", fontsize=9.6, fontweight="bold", loc="left", pad=22)

    # Era & milestone annotations — strictly separated, zero vertical-line collision!
    ax1.text(14.5, 45.4, "ASR Active\n(Confidential Malf.)", fontsize=7.8, color="#4A5568", ha="center", va="top")
    ax1.text(34.0, 45.4, "After ASR\nTermination", fontsize=7.6, color="#2C3E50", ha="center", va="top")
    ax1.text(51.2, 45.8, "Post-Inventory Window\n(2023Q1+)", fontsize=7.8, color="#1B4F72", ha="center", va="top", fontweight="bold")

    pill_m = dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="none", alpha=0.92)
    ax1.text(q_rule - 0.85, 31.8, "Oct 2021\nRule", fontsize=7.1, color=C_PURPLE, ha="right", va="center", fontweight="bold", bbox=pill_m, zorder=4)
    ax1.text(q_180 - 0.5, 13.5, "2022Q3\n(180d)", fontsize=6.9, color="#0B5345", ha="center", va="center", fontweight="bold", bbox=pill_m, zorder=4)

    # Compact 4-line stat box strictly inside blue 2023Q1+ region (x >= 44.5)
    ax1.text(57.8, 36.2,
             "Post-ASR Paired DiD (2023Q1+):\n"
             "Share Δ = −6.19 pp\n"
             "(−8.01 to −4.37, P < 0.0001)\n"
             "Harm Ratio = 0.802 (P = 0.0075)\n"
             "FZP-only & receipt-date: null",
             fontsize=6.8, ha="right", va="top", color="#1A202C", zorder=5,
             bbox=dict(boxstyle="round,pad=0.28", facecolor="white", edgecolor="#95A5A6", lw=0.75, alpha=0.97))

    ax1.legend(loc="lower center", bbox_to_anchor=(0.50, 1.01), ncol=2, frameon=False, fontsize=8.3)

    # Panel B: Matched-Window Count & Cross-Code Shift Decomposition
    folds = [
        ("GDW Harm (631→355/q)", MW["series"]["GDW_ONLY"]["fold_qtr_harm"], "#B03A2E"),
        ("GDW Malf. (2,530→2,736/q)", MW["series"]["GDW_ONLY"]["fold_qtr_malf"], "#D35400"),
        ("Ctrl Harm (67→49/q)", MW["series"]["CTRL_LFL_FZP"]["fold_qtr_harm"], "#1F618D"),
        ("Ctrl Malf. (1,122→1,404/q)", MW["series"]["CTRL_LFL_FZP"]["fold_qtr_malf"], "#5499C7"),
        ("GAG Harm (3.7→29.5/q)", MW["series"]["GAG_ONLY"]["fold_qtr_harm"], "#7D3C98"),
        ("GAG Malf. (8.3→207.5/q)", MW["series"]["GAG_ONLY"]["fold_qtr_malf"], "#8E44AD"),
    ]
    yp = np.arange(len(folds))[::-1]
    ax2.axvline(0.0, color="#333333", linewidth=1.0)
    for i, (lbl, fd, col) in enumerate(folds):
        v = np.log2(fd)
        ax2.barh(yp[i], v, height=0.58, color=col, alpha=0.88, edgecolor="#1C2833", linewidth=0.55)
        if v >= 0:
            ax2.text(v + 0.14, yp[i], f"{fd:.2f}×", va="center", ha="left", fontsize=8.1, fontweight="bold", color="#1C2833")
        else:
            ax2.text(v - 0.14, yp[i], f"{fd:.2f}× ({(fd-1)*100:+.0f}%)", va="center", ha="right", fontsize=7.9, fontweight="bold", color="#1C2833")

    ax2.set_yticks(yp)
    ax2.set_yticklabels([f[0] for f in folds], fontsize=8.3)
    ax2.set_xlim(-2.6, 5.75)
    ax2.set_xticks([-2, -1, 0, 1, 2, 3, 4, 5])
    ax2.set_xticklabels(["0.25×", "0.5×", "1×", "2×", "4×", "8×", "16×", "32×"], fontsize=8.2)
    ax2.set_xlabel("Quarterly Report Fold-Change (2023Q1–2026Q3 vs 2019Q3–2022Q4)", fontsize=8.8)
    ax2.set_title("B  Matched-Window Count & Cross-Code Shift Decomposition", fontsize=9.6, fontweight="bold", loc="left", pad=8)

    fig.suptitle("Post-Market Reporting Discontinuity & Matched-Window Stapler Decomposition",
                 fontsize=10.4, fontweight="bold", x=0.52, y=0.978, color=C_NAVY)
    save_sync(fig, "Figure_1")


def make_figure_2():
    fig = plt.figure(figsize=(7.4, 6.7), dpi=300)
    ax1 = fig.add_axes([0.105, 0.555, 0.86, 0.34])
    ax2 = fig.add_axes([0.395, 0.075, 0.57, 0.38])

    c2 = M["contrasts_2x2"]
    cats = ["Overall Reported Harm", "Thermal Report Share", "Thermal Harm Severity", "Blade/Tip Fracture Harm"]
    x = np.arange(len(cats)) * 1.25
    w = 0.24
    lfl_v = [c2["nlq_vs_lfl_pure_harm"]["rate_ref_pct"], c2["nlq_vs_lfl_thermal_share"]["rate_ref_pct"],
             c2["nlq_vs_lfl_thermal_harm"]["rate_ref_pct"], c2["nlq_vs_lfl_tipfrac_harm"]["rate_ref_pct"]]
    nlq_v = [c2["nlq_vs_lfl_pure_harm"]["rate_exp_pct"], c2["nlq_vs_lfl_thermal_share"]["rate_exp_pct"],
             c2["nlq_vs_lfl_thermal_harm"]["rate_exp_pct"], c2["nlq_vs_lfl_tipfrac_harm"]["rate_exp_pct"]]
    kns_v = [c2["nuj_vs_kns_pure_harm"]["rate_ref_pct"], c2["nuj_vs_kns_thermal_share"]["rate_ref_pct"],
             c2["nuj_vs_kns_thermal_harm"]["rate_ref_pct"], c2["nuj_vs_kns_tipfrac_harm"]["rate_ref_pct"]]
    nuj_v = [c2["nuj_vs_kns_pure_harm"]["rate_exp_pct"], c2["nuj_vs_kns_thermal_share"]["rate_exp_pct"],
             c2["nuj_vs_kns_thermal_harm"]["rate_exp_pct"], c2["nuj_vs_kns_tipfrac_harm"]["rate_exp_pct"]]

    b1 = ax1.bar(x - 1.56 * w, lfl_v, width=w * 0.90, color=C_TEAL, edgecolor="white", linewidth=0.4, label="LFL Ultrasonic OEM (Non-Y)")
    b2 = ax1.bar(x - 0.52 * w, nlq_v, width=w * 0.90, color=C_ORANGE, edgecolor="white", linewidth=0.4, label="NLQ Ultrasonic Reprocessed")
    b3 = ax1.bar(x + 0.52 * w, kns_v, width=w * 0.90, color=C_BLUE, edgecolor="white", linewidth=0.4, label="KNS Electrosurgical OEM (Non-Y)")
    b4 = ax1.bar(x + 1.56 * w, nuj_v, width=w * 0.90, color=C_AMBER, edgecolor="white", linewidth=0.4, label="NUJ Electrosurgical Reprocessed")

    for bars, col in [(b1, "#00664B"), (b2, "#9A3412"), (b3, C_NAVY), (b4, "#92400E")]:
        for bar in bars:
            hv = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2.0, hv + 1.2, f"{hv:.1f}%",
                     ha="center", va="bottom", fontsize=7.6, color=col, fontweight="bold", rotation=90, zorder=4)

    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontsize=8.3)
    ax1.set_ylim(0, 68)
    ax1.tick_params(axis="y", labelsize=8.2)
    ax1.set_ylabel("MAUDE Report Proportion (%)", fontsize=8.8)
    ax1.set_title("A  Mechanism Stratification: OEM vs Reprocessed Energy Instruments", fontsize=9.6, fontweight="bold", loc="left", pad=8)
    ax1.legend(loc="upper left", ncol=2, frameon=True, facecolor="white", edgecolor=C_LIGHT, framealpha=0.96, fontsize=7.7)

    # Panel B: Grouped energy-device contrasts (top 6) + subtle divider + stapler subgroup contrasts (bottom 2)
    energy_items = [
        ("NLQ vs LFL: Blade/Tip Fracture Harm", c2["nlq_vs_lfl_tipfrac_harm"], C_ORANGE),
        ("NLQ vs LFL: Thermal Report Share", c2["nlq_vs_lfl_thermal_share"], C_ORANGE),
        ("NLQ vs LFL: Overall Reported Harm", c2["nlq_vs_lfl_pure_harm"], C_ORANGE),
        ("KNS vs LFL: Thermal Harm Severity", c2["kns_vs_lfl_thermal_harm"], C_BLUE),
        ("NUJ vs KNS: Blade/Tip Fracture Harm", c2["nuj_vs_kns_tipfrac_harm"], C_AMBER),
        ("NUJ vs KNS: Overall Reported Harm", c2["nuj_vs_kns_pure_harm"], C_TEAL),
    ]
    stapler_items = [
        ("Staplers: Litigation vs Non-Lit. (1.4%)", c2["stap_lit_vs_nonlit_harm"], C_SLATE),
        ("Staplers: Onco. vs Benign Conv./Transf./Reop.", c2["stap_onco_vs_benign_conv_share"], C_NAVY),
    ]

    # Assign clean y positions with a 0.55 visual gap between Energy (top) and Stapler (bottom)
    y_energy = [7.6, 6.6, 5.6, 4.6, 3.6, 2.6]
    y_stap = [1.2, 0.2]
    all_rows = [(y, *item) for y, item in zip(y_energy, energy_items)] + [(y, *item) for y, item in zip(y_stap, stapler_items)]

    ax2.axvline(1.0, color=C_SLATE, linestyle="--", linewidth=0.95, zorder=1)
    ax2.axhline(1.9, color="#BDC3C7", linestyle=":", linewidth=0.9, zorder=1)
    ax2.text(175, 2.02, "Energy-device contrasts ↑", ha="right", va="bottom", fontsize=7.1, style="italic", color="#566573")
    ax2.text(175, 1.76, "Stapler subgroup contrasts ↓", ha="right", va="top", fontsize=7.1, style="italic", color="#566573")

    pill = dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.94)
    for yi, lbl, d, col in all_rows:
        or_v, lo, hi = d["logit_or"], d["ci_low"], d["ci_high"]
        ax2.plot([lo, hi], [yi, yi], color=col, linewidth=1.8, zorder=2)
        ax2.scatter([or_v], [yi], color=col, s=30, zorder=3, edgecolor="white", linewidth=0.45)
        x_txt = max(hi * 1.15, 1.14) if hi < 1.0 else hi * 1.13
        ax2.text(x_txt, yi, f"OR {or_v:.2f} ({lo:.2f}–{hi:.2f}, {fmt_p(d['fisher_p'])})",
                 va="center", ha="left", fontsize=7.5, color="#1A202C", bbox=pill, zorder=4)

    ax2.set_xscale("log")
    ax2.set_xlim(0.38, 210)
    ax2.set_ylim(-0.45, 8.25)
    ax2.xaxis.set_major_locator(FixedLocator([0.5, 1, 2, 5, 10, 20]))
    ax2.xaxis.set_major_formatter(FuncFormatter(fmt_num))
    ax2.xaxis.set_minor_locator(FixedLocator([]))
    ax2.set_yticks([r[0] for r in all_rows])
    ax2.set_yticklabels([r[1] for r in all_rows], fontsize=8.0)
    ax2.tick_params(axis="x", labelsize=8.2)
    ax2.set_xlabel("Odds Ratio (95% CI, log scale)", fontsize=8.8)
    ax2.set_title("B  Odds Ratios for Selected Reporting Outcomes", fontsize=9.6, fontweight="bold", loc="left", pad=8)

    fig.suptitle("Divergent Safety Profile of Reprocessed vs OEM Surgical Energy Devices",
                 fontsize=10.4, fontweight="bold", x=0.52, y=0.968, color=C_NAVY)
    save_sync(fig, "Figure_2")


def make_figure_3():
    fig = plt.figure(figsize=(7.4, 7.6), dpi=300)
    ax1 = fig.add_axes([0.11, 0.68, 0.855, 0.235])
    ax2 = fig.add_axes([0.395, 0.07, 0.57, 0.45])

    # Panel A: 300-Case Decoupled Narrative Audit
    aud = M["audit_300_grras"]
    byc = aud["by_code_malf_audit"]
    codes_ord = ["OCW", "GAG", "GDW", "NLQ", "NUJ", "LFL", "KNS", "FZP"]
    rates = [100.0 * byc[c]["consensus_harm"] / byc[c]["n"] for c in codes_ord]
    cnts = [byc[c]["consensus_harm"] for c in codes_ord]
    ns = [byc[c]["n"] for c in codes_ord]
    y1 = np.arange(len(codes_ord))[::-1]
    bcols = [C_ORANGE if k > 0 else C_LIGHT for k in cnts]
    ax1.barh(y1, rates, height=0.62, color=bcols, edgecolor=C_SLATE, linewidth=0.45)
    ax1.set_yticks(y1)
    ax1.set_yticklabels(codes_ord, fontsize=8.3, fontweight="bold")
    ax1.set_xlim(0, 21.5)
    ax1.tick_params(axis="x", labelsize=8.2)
    ax1.set_xlabel("Concordant Clinical Harm Inside Coded Malfunctions (%)", fontsize=8.8)
    ax1.set_title("A  300-Case Decoupled Programmatic Narrative Audit (n = 192 Malfunctions)", fontsize=9.6, fontweight="bold", loc="left", pad=7)
    for yi, rt, k, n in zip(y1, rates, cnts, ns):
        ax1.text(rt + 0.35, yi, f"{k}/{n} ({rt:.1f}%)", va="center", ha="left", fontsize=7.9,
                 color="#9A3412" if k > 0 else C_SLATE, fontweight="bold" if k > 0 else "normal")

    ha, ma = aud["harm_agreement"], aud["mech_agreement"]
    g_txt = (
        f"Equal-Allocation Yield: 8/192 (4.2%; CI 1.8%–8.0%)\n"
        f"Single-Case (excl. 2 lit.): 6/190 (3.2%)\n"
        f"Harm κ = {ha['kappa']:.3f} (Gwet AC1 = {ha['ac1']:.3f})\n"
        f"Mechanism κ = {ma['kappa']:.3f} (AC1 = {ma['ac1']:.3f})"
    )
    ax1.text(21.1, 0.25, g_txt, ha="right", va="bottom", fontsize=7.5, color="#1A202C",
             bbox=dict(boxstyle="round,pad=0.33", facecolor="white", edgecolor=C_NAVY, linewidth=0.75, alpha=0.97))

    # Panel B: All 18 Agency-Matched Tri-National Pairs with proxy markers & unambiguous 2020 labels
    proxy_set = set(str(x) for x in V34["trinational_sensitivity"]["proxy_fda_events"])
    ldf = LAG_DF.sort_values(["agency", "lag_vs_fda_post_days", "fda_event_id"]).reset_index(drop=True)
    y2 = np.arange(len(ldf))
    ax2.axvline(0, color=C_SLATE, linestyle="--", linewidth=0.95, zorder=1)

    oem_short = {
        "MEDTRONIC_COVIDIEN": "Medtronic", "ETHICON_JJ": "Ethicon", "OLYMPUS": "Olympus",
        "TELEFLEX_WECK": "Teleflex", "APPLIED_MEDICAL": "Applied", "REPROC_STRYKER_SUST": "Stryker Reproc.",
    }

    ylbls = []
    for yi, r in ldf.iterrows():
        lag = float(r["lag_vs_fda_post_days"])
        eid = str(r["fda_event_id"])
        is_proxy = eid in proxy_set
        col = C_BLUE if r["agency"] == "Health_Canada" else C_ORANGE
        ax2.plot([0, lag], [yi, yi], color=col, linewidth=1.45, alpha=0.88, zorder=2)
        if is_proxy:
            ax2.scatter([lag], [yi], facecolors="white", edgecolors=col, s=30, linewidths=1.35, zorder=3)
        else:
            ax2.scatter([lag], [yi], facecolors=col, edgecolors="white", s=30, linewidths=0.4, zorder=3)
        ax2.text(lag - 2.4, yi, f"{int(lag)} d", va="center", ha="right", fontsize=7.6, color=col, fontweight="bold")

        ag = "HC" if r["agency"] == "Health_Canada" else "UK"
        oem = oem_short.get(r["oem"], r["oem"][:8])
        yr = str(r["fda_init_date"])[:4]
        if eid == "86214":
            lbl = f"{ag} | {r['fda_code']} {oem} Endo GIA ({yr}, #86214)"
        elif eid == "86886":
            lbl = f"{ag} | {r['fda_code']} {oem} TA Vasc. ({yr}, #86886)"
        elif eid in ("90362", "96750"):
            lbl = f"{ag} | {r['fda_code']} {oem} ({yr}, #{eid})"
        else:
            lbl = f"{ag} | {r['fda_code']} {oem} ({yr})"
        if is_proxy:
            lbl += "†"
        ylbls.append(lbl)

    ax2.set_yticks(y2)
    ax2.set_yticklabels(ylbls, fontsize=7.6)
    ax2.set_xlim(-146, 8)
    ax2.set_ylim(-0.8, 17.8)
    ax2.tick_params(axis="x", labelsize=8.2)
    ax2.set_xlabel("Disclosure Lag vs US FDA Public Posting (Days; Negative = Earlier International Alert)", fontsize=8.5)
    ax2.set_title("B  Tri-National Recall Disclosure Lag (18 Pairs; 16 Unique FDA Events)", fontsize=9.5, fontweight="bold", loc="left", pad=32)

    handles = [
        Line2D([0], [0], color=C_BLUE, marker="o", markersize=5.0, lw=1.45, label="Health Canada (n = 8, med −33.0 d)"),
        Line2D([0], [0], color=C_ORANGE, marker="o", markersize=5.0, lw=1.45, label="UK MHRA (n = 10, med −33.0 d)"),
        Line2D([0], [0], color=C_SLATE, marker="o", markerfacecolor="white", markeredgewidth=1.3, markersize=5.0, lw=0, label="†FDA enforcement report-date proxy (n = 6)"),
    ]
    ax2.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.45, 1.01), ncol=2, frameon=True, facecolor="white", edgecolor=C_LIGHT, fontsize=7.3, columnspacing=1.0)

    lag_txt = (
        "18/18 pairs (16/16 FDA events) earlier\n"
        "Pooled & event-level med: −33.0 d (P ≤ 0.0004)\n"
        "Direct posting only (n = 12): −34.0 d (P = 0.0005)\n"
        "FDA init-to-post lag: +51 d (n = 159)"
    )
    ax2.text(-143, 17.2, lag_txt, ha="left", va="top", fontsize=7.2, color="#1A202C",
             bbox=dict(boxstyle="round,pad=0.33", facecolor="white", edgecolor=C_TEAL, linewidth=0.75, alpha=0.97))

    fig.suptitle("Programmatic Narrative Audit & Tri-National Recall Synchronization",
                 fontsize=10.4, fontweight="bold", x=0.52, y=0.968, color=C_NAVY)
    save_sync(fig, "Figure_3")


if __name__ == "__main__":
    make_figure_1()
    make_figure_2()
    make_figure_3()
