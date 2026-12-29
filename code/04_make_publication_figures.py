#!/usr/bin/env python3
"""Generate publication-grade vector Main Figures 1-3 and Supplementary Figures S1-S4.

Unified Times New Roman (pdf.fonttype=42, Type 3 = 0), Okabe-Ito colorblind-safe palette,
zero background gridlines, zero text overlap:
  - Figure 1: Dual-era harm-report share trajectory + matched-window count/Kitagawa decomposition.
  - Figure 2: Energy mechanism stratification + grouped Forest plot (fixed NUJ amber #E69F00 color).
  - Figure 3: 300-case decoupled audit (with volume-weighted & real-IMDRF kappa) + all 33 verified
              model-line tri-national recall pairs (28 unique FDA events; direct vs proxy distinguished).
  - Figures S1-S4: Pure Times New Roman 300-DPI PNGs synced with final quasibinomial, paired pre-trend,
              clean-baseline event study, and unified 8-model 510(k) survival ledger.
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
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
REPO_DIR = CODE_DIR.parent
RES_DIR = REPO_DIR / "results"
FIG_DIR = REPO_DIR / "figures"
PREV_DIR = FIG_DIR / "previews"
FIG_DIR.mkdir(parents=True, exist_ok=True)
PREV_DIR.mkdir(parents=True, exist_ok=True)

M = json.loads((RES_DIR / "master_results.json").read_text())
MW = json.loads((RES_DIR / "matched_window_and_perm.json").read_text())["matched_common_window"]["impl_cut_2023Q1"]
SENS = json.loads((RES_DIR / "kitagawa_imdrf_and_audit_sensitivities.json").read_text())
PANEL = pd.read_csv(RES_DIR / "surgical_did_quarterly_panel.csv")
SURV_DF = pd.read_csv(RES_DIR / "surgical_510k_survival.csv")
LAG_DF = pd.read_csv(RES_DIR / "surgical_trinational_pairs.csv")

C_NAVY = "#1B365D"
C_BLUE = "#0072B2"
C_SKY = "#56B4E9"
C_VERM = "#C0392B"
C_ORANGE = "#D55E00"
C_TEAL = "#009E73"
C_AMBER = "#E69F00"
C_PURPLE = "#7D3C98"
C_SLATE = "#4A5568"
C_LIGHT = "#D5DBDB"


def fmt_p(p: float) -> str:
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return "NA"
    if p < 0.0001:
        return "P<0.0001"
    if p < 0.001:
        return f"P={p:.4f}"
    if p < 0.01:
        return f"P={p:.3f}"
    return f"P={p:.2f}"


def fmt_num(x, _pos=None):
    if x >= 1000:
        return f"{int(round(x)):,}"
    if abs(x - round(x)) < 1e-6:
        return f"{int(round(x))}"
    return f"{x:g}"


def save_main(fig, name: str):
    pdf_out = FIG_DIR / f"{name}.pdf"
    png_out = PREV_DIR / f"{name}.png"
    fig.savefig(pdf_out, bbox_inches="tight", dpi=300)
    fig.savefig(png_out, bbox_inches="tight", dpi=300)
    plt.close(fig)
    print(f"Saved {name}.pdf ({pdf_out.stat().st_size:,} bytes) + 300 DPI PNG")


def save_supp(fig, name: str):
    pdf_out = FIG_DIR / f"{name}.pdf"
    png_out = PREV_DIR / f"{name}.png"
    fig.savefig(pdf_out, bbox_inches="tight", dpi=300)
    fig.savefig(png_out, bbox_inches="tight", dpi=300)
    plt.close(fig)
    print(f"Saved supp {name}.png ({png_out.stat().st_size:,} bytes)")


def make_figure_1():
    fig = plt.figure(figsize=(7.6, 6.9), dpi=300)
    ax1 = fig.add_axes([0.11, 0.54, 0.86, 0.325])
    ax2 = fig.add_axes([0.275, 0.072, 0.695, 0.335])

    p_tr = PANEL[(PANEL["spec"] == "primary_doe_stap_vs_lflfzp") & (PANEL["treat"] == 1)].sort_values("quarter")
    p_ct = PANEL[(PANEL["spec"] == "primary_doe_stap_vs_lflfzp") & (PANEL["treat"] == 0)].sort_values("quarter")
    qs = p_tr["quarter"].tolist()
    x = np.arange(len(qs))

    q_asr = qs.index("2019Q3")
    q_rule = qs.index("2021Q4")
    q_180 = qs.index("2022Q3")
    q_impl = qs.index("2023Q1")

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
    ax1.set_ylim(0, 49.0)
    ax1.set_yticks([0, 10, 20, 30, 40])
    ax1.tick_params(axis="y", labelsize=8.2)
    ax1.set_ylabel("Conditional Harm-Report Share (%)", fontsize=8.8)
    ax1.set_xlabel("Clinical Event Quarter (FDA MAUDE Date of Event)", fontsize=8.8)
    ax1.set_title("A  Dual-Era Conditional Harm-Report Share Trajectory", fontsize=9.6, fontweight="bold", loc="left", pad=22)

    ax1.text(14.5, 46.2, "ASR Active\n(Confidential Malf.)", fontsize=7.8, color="#4A5568", ha="center", va="top")
    ax1.text(34.0, 46.2, "Clean Pre-Rule\n(2019Q3–2021Q3)", fontsize=7.5, color="#2C3E50", ha="center", va="top")
    ax1.text(51.2, 46.5, "Post-Inventory Window\n(2023Q1+)", fontsize=7.8, color="#1B4F72", ha="center", va="top", fontweight="bold")

    pill_m = dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="none", alpha=0.92)
    ax1.text(q_rule - 0.85, 31.8, "Oct 2021\nRule", fontsize=7.1, color=C_PURPLE, ha="right", va="center", fontweight="bold", bbox=pill_m, zorder=4)
    ax1.text(q_180 - 0.5, 13.5, "2022Q3\n(180d)", fontsize=6.9, color="#0B5345", ha="center", va="center", fontweight="bold", bbox=pill_m, zorder=4)

    ax1.text(
        57.8, 37.8,
        "2023Q1+: −6.19 pp (P<0.0001)\n"
        "Clean ref: −5.22 pp; Ratio 0.852\n"
        "2021Q4: −3.23 pp (P=0.063)\n"
        "Quasi-Binom OR 0.888 (P=0.43)\n"
        "FZP-only & receipt-date: null",
        fontsize=6.35, ha="right", va="top", color="#1A202C", zorder=5,
        bbox=dict(boxstyle="round,pad=0.26", facecolor="white", edgecolor="#95A5A6", lw=0.75, alpha=0.97),
    )
    ax1.legend(loc="lower center", bbox_to_anchor=(0.50, 1.01), ncol=2, frameon=False, fontsize=8.3)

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
            ax2.text(v + 0.14, yp[i], f"{fd:.2f}×", va="center", ha="left", fontsize=8.0, fontweight="bold", color="#1C2833")
        else:
            ax2.text(v - 0.14, yp[i], f"{fd:.2f}× ({(fd-1)*100:+.0f}%)", va="center", ha="right", fontsize=7.8, fontweight="bold", color="#1C2833")

    ax2.text(
        5.6, 4.95,
        "Kitagawa Decomposition (−8.45 pp):\n"
        "Within-code rate: −8.83 pp (GDW −8.16)\n"
        "Between-code mix: +0.38 pp (positive)\n"
        "GAG harm (+25.8/q) = 9.4% of GDW drop",
        fontsize=6.7, ha="right", va="top", color="#1A202C",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="white", edgecolor="#95A5A6", lw=0.75, alpha=0.96),
    )

    ax2.set_yticks(yp)
    ax2.set_yticklabels([f[0] for f in folds], fontsize=8.2)
    ax2.set_xlim(-2.6, 5.85)
    ax2.set_xticks([-2, -1, 0, 1, 2, 3, 4, 5])
    ax2.set_xticklabels(["0.25×", "0.5×", "1×", "2×", "4×", "8×", "16×", "32×"], fontsize=8.2)
    ax2.set_xlabel("Quarterly Report Fold-Change (2023Q1–2026Q3 vs 2019Q3–2022Q4)", fontsize=8.7)
    ax2.set_title("B  Matched-Window Count & Kitagawa Decomposition (Non-Causal)", fontsize=9.5, fontweight="bold", loc="left", pad=8)

    fig.suptitle("Post-Market Reporting Discontinuity & Matched-Window Stapler Decomposition",
                 fontsize=10.3, fontweight="bold", x=0.52, y=0.978, color=C_NAVY)
    save_main(fig, "Figure_1")


def make_figure_2():
    fig = plt.figure(figsize=(7.5, 6.8), dpi=300)
    ax1 = fig.add_axes([0.105, 0.555, 0.86, 0.34])
    ax2 = fig.add_axes([0.415, 0.075, 0.55, 0.385])

    c2 = M["contrasts_2x2"]
    cats = ["Overall Reported\nHarm", "Broad Thermal\nScreen Share", "Cond. Harm in\nBroad Thermal", "Cond. Harm in\nFracture Screen"]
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
                     ha="center", va="bottom", fontsize=7.5, color=col, fontweight="bold", rotation=90, zorder=4)

    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontsize=8.0)
    ax1.set_ylim(0, 68)
    ax1.tick_params(axis="y", labelsize=8.2)
    ax1.set_ylabel("MAUDE Reported Proportion (%)", fontsize=8.7)
    ax1.set_title("A  Reported-Harm & Keyword-Screen Stratification (No Use Denominator)", fontsize=9.3, fontweight="bold", loc="left", pad=8)
    ax1.legend(loc="upper left", ncol=2, frameon=True, facecolor="white", edgecolor=C_LIGHT, framealpha=0.96, fontsize=7.6)

    # Panel B: FIXED color conflict! NUJ vs KNS Overall Reported Harm uses C_AMBER (#E69F00), matching NUJ bar in Panel A!
    im = SENS["energy_imdrf_and_strict_thermal_contrasts"]
    energy_items = [
        ("NLQ vs LFL: Fracture-Screen Reported Harm", c2["nlq_vs_lfl_tipfrac_harm"], C_ORANGE),
        ("NLQ (Y) vs LFL: IMDRF Break/Detach Harm", {"logit_or": im["nlqY_vs_lflNotY_imdrf_break_detach_harm"]["logit_or"], "ci_low": im["nlqY_vs_lflNotY_imdrf_break_detach_harm"]["ci_low"], "ci_high": im["nlqY_vs_lflNotY_imdrf_break_detach_harm"]["ci_high"], "fisher_p": im["nlqY_vs_lflNotY_imdrf_break_detach_harm"]["fisher_p"]}, C_ORANGE),
        ("NLQ vs LFL: Broad Thermal-Screen Share", c2["nlq_vs_lfl_thermal_share"], C_ORANGE),
        ("NLQ (Y) vs LFL: IMDRF Patient Burn Share", {"logit_or": im["nlqY_vs_lflNotY_imdrf_patient_burn_share"]["logit_or"], "ci_low": im["nlqY_vs_lflNotY_imdrf_patient_burn_share"]["ci_low"], "ci_high": im["nlqY_vs_lflNotY_imdrf_patient_burn_share"]["ci_high"], "fisher_p": im["nlqY_vs_lflNotY_imdrf_patient_burn_share"]["fisher_p"]}, C_ORANGE),
        ("NLQ (Y) vs LFL: Overall Reported Harm", c2["nlq_vs_lfl_pure_harm"], C_ORANGE),
        ("KNS vs LFL: Broad Thermal Reported Harm", c2["kns_vs_lfl_thermal_harm"], C_BLUE),
        ("NUJ (Y) vs KNS: Overall Reported Harm", c2["nuj_vs_kns_pure_harm"], C_AMBER),
    ]
    stapler_items = [
        ("Staplers: Litigation vs Non-Lit. Harm (1.4%)", c2["stap_lit_vs_nonlit_harm"], C_SLATE),
        ("Staplers: Onco. vs Benign Conv./Transf./Reop.", c2["stap_onco_vs_benign_conv_share"], C_NAVY),
    ]

    y_energy = [8.6, 7.6, 6.6, 5.6, 4.6, 3.6, 2.6]
    y_stap = [1.15, 0.15]
    all_rows = [(y, *item) for y, item in zip(y_energy, energy_items)] + [(y, *item) for y, item in zip(y_stap, stapler_items)]

    ax2.axvline(1.0, color=C_SLATE, linestyle="--", linewidth=0.95, zorder=1)
    ax2.axhline(1.88, color="#BDC3C7", linestyle=":", linewidth=0.9, zorder=1)
    ax2.text(235, 2.00, "Energy-device contrasts ↑", ha="right", va="bottom", fontsize=7.0, style="italic", color="#566573")
    ax2.text(235, 1.74, "Stapler internal-validity contrasts ↓", ha="right", va="top", fontsize=7.0, style="italic", color="#566573")

    pill = dict(boxstyle="round,pad=0.10", facecolor="white", edgecolor="none", alpha=0.94)
    for yi, lbl, d, col in all_rows:
        or_v, lo, hi = d["logit_or"], d["ci_low"], d["ci_high"]
        ax2.plot([lo, hi], [yi, yi], color=col, linewidth=1.8, zorder=2)
        ax2.scatter([or_v], [yi], color=col, s=28, zorder=3, edgecolor="white", linewidth=0.45)
        x_txt = max(hi * 1.15, 1.14) if hi < 1.0 else hi * 1.13
        ax2.text(x_txt, yi, f"OR {or_v:.2f} ({lo:.2f}–{hi:.2f}, {fmt_p(d['fisher_p'])})",
                 va="center", ha="left", fontsize=7.2, color="#1A202C", bbox=pill, zorder=4)

    ax2.set_xscale("log")
    ax2.set_xlim(0.38, 280)
    ax2.set_ylim(-0.45, 9.25)
    ax2.xaxis.set_major_locator(FixedLocator([0.5, 1, 2, 5, 10, 20]))
    ax2.xaxis.set_major_formatter(FuncFormatter(fmt_num))
    ax2.xaxis.set_minor_locator(FixedLocator([]))
    ax2.set_yticks([r[0] for r in all_rows])
    ax2.set_yticklabels([r[1] for r in all_rows], fontsize=7.6)
    ax2.tick_params(axis="x", labelsize=8.1)
    ax2.set_xlabel("Reported-Outcome Odds Ratio (95% CI, log scale)", fontsize=8.6)
    ax2.set_title("B  Energy-Device (Broad & IMDRF) and Stapler Internal-Validity Odds Ratios", fontsize=9.1, fontweight="bold", loc="left", pad=8)

    fig.suptitle("Divergent Reported-Harm Profile of Reprocessed vs OEM Surgical Energy Devices",
                 fontsize=10.2, fontweight="bold", x=0.52, y=0.968, color=C_NAVY)
    save_main(fig, "Figure_2")


def make_figure_3():
    fig = plt.figure(figsize=(7.6, 9.8), dpi=300)
    ax1 = fig.add_axes([0.11, 0.745, 0.855, 0.195])
    ax2 = fig.add_axes([0.415, 0.055, 0.55, 0.59])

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
    ax1.set_yticklabels(codes_ord, fontsize=8.2, fontweight="bold")
    ax1.set_xlim(0, 22.0)
    ax1.tick_params(axis="x", labelsize=8.1)
    ax1.set_xlabel("Concordant Clinical Harm Inside Coded Malfunctions (%)", fontsize=8.6)
    ax1.set_title("A  300-Case Decoupled Programmatic Narrative Audit (n = 192 Malfunctions)", fontsize=9.4, fontweight="bold", loc="left", pad=6)
    for yi, rt, k, n in zip(y1, rates, cnts, ns):
        ax1.text(rt + 0.35, yi, f"{k}/{n} ({rt:.1f}%)", va="center", ha="left", fontsize=7.8,
                 color="#9A3412" if k > 0 else C_SLATE, fontweight="bold" if k > 0 else "normal")

    sr = SENS["audit_300_stratified_reliability"]
    vw = SENS["audit_300_volume_weighted_projection"]
    g_txt = (
        f"Equal-Alloc. Yield: 8/192 (4.2%; 6/190 [3.2%] single-case)\n"
        f"Volume-Weighted Census Proj.: {vw['by_post2003_malfunction_volume_all']['pct']:.2f}% "
        f"({vw['by_post2003_malfunction_volume_single_case']['pct']:.2f}% single-case)\n"
        f"Harm κ = {sr['all_300_harm']['kappa']:.3f} (AC1 = {sr['all_300_harm']['ac1']:.3f}; Malf AC1 = {sr['malf_192_harm']['ac1']:.3f})\n"
        f"Decoupled IMDRF Mech. κ = {sr['all_300_mech']['kappa']:.3f} (AC1 = {sr['all_300_mech']['ac1']:.3f})"
    )
    ax1.text(21.6, 0.25, g_txt, ha="right", va="bottom", fontsize=7.0, color="#1A202C",
             bbox=dict(boxstyle="round,pad=0.30", facecolor="white", edgecolor=C_NAVY, linewidth=0.75, alpha=0.97))

    # Panel B: All 33 Verified Model-Line Tri-National Pairs (28 Unique FDA Events)
    ldf = LAG_DF.sort_values(["agency", "lag_vs_fda_post_days", "fda_event_id"]).reset_index(drop=True)
    y2 = np.arange(len(ldf))
    ax2.axvline(0, color=C_SLATE, linestyle="--", linewidth=0.95, zorder=1)

    oem_short = {
        "MEDTRONIC_COVIDIEN": "Medtronic", "ETHICON_JJ": "Ethicon", "OLYMPUS": "Olympus",
        "TELEFLEX_WECK": "Teleflex", "APPLIED_MEDICAL": "Applied",
        "REPROC_STRYKER_SUST": "Stryker Reproc.", "INTUITIVE_SURGICAL": "Intuitive", "B_BRAUN": "Aesculap",
    }
    ml_short = {
        "MEDTRONIC_SIGNIA_HANDLE": "Signia Hdl",
        "MEDTRONIC_SIGNIA_CURVED_TIP": "Signia CT",
        "MEDTRONIC_EEA_HEMORRHOID": "EEA Hem.",
        "MEDTRONIC_EEA_CIRCULAR": "EEA Circ.",
        "MEDTRONIC_TA_VASCULAR": "TA Vasc.",
        "MEDTRONIC_ENDOGIA_UNIVERSAL": "Endo GIA",
        "MEDTRONIC_ENDOGIA_TRISTAPLE": "Tri-Staple",
        "MEDTRONIC_ENDO_STITCH": "EndoStitch",
        "ETHICON_ECHELON_VASCULAR": "Echelon Vasc.",
        "ETHICON_ECHELON_GST": "Echelon GST",
        "ETHICON_PROXIMATE_PPH_HCS": "Prox. PPH",
        "ETHICON_PROXIMATE_ILS": "Prox. ILS",
        "INTUITIVE_ENDOWRIST_STAPLER": "EndoWrist",
        "ULTRASONIC_HARMONIC_ACE": "Harm. ACE+",
        "ULTRASONIC_HARMONIC_ACE7": "Harm. ACE+7",
        "ULTRASONIC_HARMONIC_HD1000": "Harm. HD1000",
        "ULTRASONIC_HARMONIC_FOCUS": "Harm. Focus",
        "ULTRASONIC_THUNDERBEAT": "Thunderbeat",
        "CLIP_TELEFLEX_HEMOLOK": "Hem-o-lok",
        "CLIP_TELEFLEX_HORIZON": "Horizon",
        "CLIP_ETHICON_LIGACLIP": "Ligamax",
        "CLIP_AESCULAP_DS": "DS Clip",
        "CLIP_APPLIED_CA090": "CA090",
    }

    ylbls = []
    for yi, r in ldf.iterrows():
        lag = float(r["lag_vs_fda_post_days"])
        eid = str(r["fda_event_id"])
        is_proxy = bool(r["is_enforcement_proxy"])
        col = C_BLUE if r["agency"] == "Health_Canada" else C_ORANGE
        ax2.plot([0, lag], [yi, yi], color=col, linewidth=1.35, alpha=0.88, zorder=2)
        if is_proxy:
            ax2.scatter([lag], [yi], facecolors="white", edgecolors=col, s=24, linewidths=1.25, zorder=3)
        else:
            ax2.scatter([lag], [yi], facecolors=col, edgecolors="white", s=24, linewidths=0.35, zorder=3)
        ax2.text(lag - 2.3, yi, f"{int(lag)} d", va="center", ha="right", fontsize=6.9, color=col, fontweight="bold")

        ag = "HC" if r["agency"] == "Health_Canada" else "UK"
        oem = oem_short.get(r["oem"], r["oem"][:8])
        ml = ml_short.get(r["subproduct"], "")
        yr = str(r["fda_init_date"])[:4]
        lbl = f"{ag} | {r['fda_code']} {oem} {ml} ({yr}, #{eid})"
        if is_proxy:
            lbl += "†"
        ylbls.append(lbl)

    ax2.set_yticks(y2)
    ax2.set_yticklabels(ylbls, fontsize=6.7)
    ax2.set_xlim(-146, 8)
    ax2.set_ylim(-0.8, len(ldf) - 0.2)
    ax2.tick_params(axis="x", labelsize=8.1)
    ax2.set_xlabel("Disclosure Lag vs US FDA Public Posting / Proxy (Days; Negative = Earlier International Alert)", fontsize=8.1)
    ax2.set_title("B  Same-Entity Model-Line Tri-National Recall Lag (33 Pairs; 28 Unique FDA Events)", fontsize=9.2, fontweight="bold", loc="left", pad=32)

    tv = SENS["trinational_sensitivities"]
    handles = [
        Line2D([0], [0], color=C_BLUE, marker="o", markersize=4.6, lw=1.35, label=f"Health Canada (n = {tv['n_pairs_hc']}, med {tv['hc_pairs_vs_post']['median']:.1f} d)"),
        Line2D([0], [0], color=C_ORANGE, marker="o", markersize=4.6, lw=1.35, label=f"UK MHRA (n = {tv['n_pairs_uk']}, med {tv['uk_pairs_vs_post']['median']:.1f} d)"),
        Line2D([0], [0], color=C_SLATE, marker="o", markerfacecolor="white", markeredgewidth=1.25, markersize=4.6, lw=0, label=f"†FDA enforcement report-date proxy (n = {tv['n_proxy_pairs']})"),
    ]
    ax2.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.45, 1.008), ncol=2, frameon=True, facecolor="white", edgecolor=C_LIGHT, fontsize=7.0, columnspacing=0.9)

    lag_txt = (
        f"33/33 pairs (28/28 FDA events) earlier\n"
        f"All pairs (post/proxy): med {tv['all_pairs_vs_post']['median']:.1f} d (P < 0.0001)\n"
        f"Direct FDA posting only (n = {tv['n_direct_pairs']}): {tv['direct_posting_only_pairs']['median']:.1f} d (P = 0.0007)\n"
        f"Event-dedup (n = {tv['n_unique_fda_events']}): {tv['unique_events_mean']['median']:.1f} d; Excl. boundary (n = 31): −30.0 d\n"
        f"US FDA init-to-post: +51 d (+48 d direct, n = 116)"
    )
    ax2.text(-143, 32.3, lag_txt, ha="left", va="top", fontsize=6.7, color="#1A202C",
             bbox=dict(boxstyle="round,pad=0.30", facecolor="white", edgecolor=C_TEAL, linewidth=0.75, alpha=0.97))

    fig.suptitle("Programmatic Narrative Audit & Tri-National Recall Synchronization",
                 fontsize=10.3, fontweight="bold", x=0.52, y=0.985, color=C_NAVY)
    save_main(fig, "Figure_3")


def make_supp_figures():
    # --- S1: Recall Root Causes & Full 2012-2025 GAG Annual Malfunctions (explicitly showing 2022 & 2023!) ---
    fig = plt.figure(figsize=(7.4, 4.4), dpi=300)
    ax1 = fig.add_axes([0.22, 0.14, 0.31, 0.70])
    ax2 = fig.add_axes([0.62, 0.14, 0.35, 0.70])

    rc = M["recall_root_causes_all"]
    rc_map = [
        ("Mechanical / Staple /\nBlade / Clip", rc.get("Mechanical_Staple_Blade_Clip", 0), C_NAVY),
        ("Sterility / Packaging\nBreach", rc.get("Sterility_Packaging_Contamination", 0), C_TEAL),
        ("Powered Electronics /\nSoftware", rc.get("Powered_Electronics_Software", 0), C_BLUE),
        ("Thermal / Insulation /\nArcing", rc.get("Thermal_Insulation_Energy", 0), C_ORANGE),
        ("Administrative /\nLabeling Only", rc.get("Administrative_Labeling", 0), C_SLATE),
    ][::-1]
    y1 = np.arange(len(rc_map))
    tot_r = sum(x[1] for x in rc_map)
    ax1.barh(y1, [x[1] for x in rc_map], height=0.58, color=[x[2] for x in rc_map], edgecolor="white")
    ax1.set_yticks(y1)
    ax1.set_yticklabels([x[0] for x in rc_map], fontsize=7.6)
    ax1.set_xlim(0, 460)
    ax1.set_xlabel("FDA Recall Records (N = 546)", fontsize=8.2)
    ax1.set_title("A  FDA Recall Root Causes", loc="left", fontsize=9.0, fontweight="bold", pad=7)
    for yi, (_, cnt, _) in enumerate(rc_map):
        ax1.text(cnt + 8, yi, f"{cnt} ({100.0*cnt/tot_r:.1f}%)", va="center", ha="left", fontsize=7.4, color="#1A202C")

    gag_yr = SENS["gag_annual_doe_2012_2026Q3"]
    yrs = [int(y) for y in sorted(gag_yr.keys()) if int(y) <= 2025]
    malfs = [gag_yr[str(y)]["malfunction"] for y in yrs]
    bcols = [C_ORANGE if y >= 2024 else (C_AMBER if y in (2022, 2023) else C_SKY) for y in yrs]
    ax2.bar(yrs, malfs, width=0.68, color=bcols, edgecolor="white", linewidth=0.4)
    ax2.axvline(2021.75, color=C_NAVY, linestyle="--", linewidth=0.95)
    ax2.text(2021.5, 1080, "Oct 2021\nClass II Rule", ha="right", va="top", fontsize=7.2, color=C_NAVY, fontweight="bold")
    for y_t in (2022, 2023, 2024, 2025):
        v = gag_yr[str(y_t)]["malfunction"]
        x_off = 0.22 if y_t == 2022 else 0.0
        ax2.text(y_t + x_off, v + 22, f"{v:,}", ha="center", va="bottom", fontsize=7.1, fontweight="bold", color="#9A3412" if y_t >= 2024 else C_SLATE)
    ax2.set_ylim(0, 1160)
    ax2.set_xticks(yrs[::2])
    ax2.set_xticklabels([str(y) for y in yrs[::2]], fontsize=7.5)
    ax2.set_xlabel("Event Year (Full Years 2012–2025)", fontsize=8.2)
    ax2.set_ylabel("Annual GAG Malfunctions (n)", fontsize=8.2)
    ax2.set_title("B  Annual GAG Malfunctions (2012–2025)", loc="left", fontsize=9.0, fontweight="bold", pad=7)
    ax2.text(2012.0, 720, "2016–2021 mean: 39.3/yr\n2022: 28 | 2023: 163\n2024–2025 mean: 908.0/yr\n(23.1×; 2026Q1–Q3: 1,134)",
             ha="left", va="top", fontsize=7.1, color="#1A202C",
             bbox=dict(boxstyle="round,pad=0.30", facecolor="white", edgecolor=C_LIGHT, alpha=0.96))
    fig.suptitle("Supplementary Figure S1: Recall Root Causes & Annual GAG Filing Trajectory",
                 fontsize=9.6, fontweight="bold", x=0.52, y=0.96, color=C_NAVY)
    save_supp(fig, "Figure_S1")

    # --- S2: 24-Specification Multiverse (updated M03/M08 quasibinomial & M04 paired pre-trend!) ---
    fig = plt.figure(figsize=(7.5, 8.6), dpi=300)
    ax1 = fig.add_axes([0.45, 0.39, 0.515, 0.52])
    ax2 = fig.add_axes([0.30, 0.11, 0.665, 0.185])

    mv = [dict(x) for x in M["multiverse_24"]]
    # Sync M02 (quasibinomial), M05/M06/M07/M09 (primary paired-quarter 29-qtr HAC) with Main Table 2 & Table S8!
    mw_all = json.loads((RES_DIR / "matched_window_and_perm.json").read_text())["matched_common_window"]
    p21 = mw_all["rule_cut_2021Q4"]["did_log_counts_hac"]["STAPLERS_GDW_GAG_vs_CTRL"]["harm_share_did_pp"]
    p23 = mw_all["impl_cut_2023Q1"]["did_log_counts_hac"]["STAPLERS_GDW_GAG_vs_CTRL"]
    # Paired 2022Q3 HAC exact
    t22 = PANEL[(PANEL["spec"]=="primary_doe_stap_vs_lflfzp")&(PANEL["treat"]==1)&(PANEL["quarter"]>="2019Q3")].merge(
          PANEL[(PANEL["spec"]=="primary_doe_stap_vs_lflfzp")&(PANEL["treat"]==0)&(PANEL["quarter"]>="2019Q3")], on="quarter", suffixes=("_t","_c")).sort_values("quarter")
    import statsmodels.api as sm
    m22p = sm.OLS(t22["harm_pct_t"].values - t22["harm_pct_c"].values, sm.add_constant((t22["quarter"]>="2022Q3").astype(float).values)).fit(cov_type="HAC", cov_kwds={"maxlags":4,"use_correction":True}, use_t=True)
    d_prim_b = M["did_natural_experiment"]["python"]["primary_doe_stap_vs_lflfzp"]["binom_post"]
    im_c = SENS["energy_imdrf_and_strict_thermal_contrasts"]
    def _exact_or(d):
        a, n1, c, n2 = d["a"], d["n1"], d["c"], d["n2"]
        return (a * (n2 - c)) / ((n1 - a) * c)
    for item in mv:
        if item["id"] == "M02":
            item["ci_low"], item["ci_high"], item["p"] = d_prim_b["qb_ci_low"], d_prim_b["qb_ci_high"], d_prim_b["qb_p"]
        elif item["id"] == "M05":
            item["est"], item["ci_low"], item["ci_high"], item["p"] = p21["est"], p21["ci_low"], p21["ci_high"], p21["p"]
        elif item["id"] == "M06":
            c22 = m22p.conf_int()[1]
            item["est"], item["ci_low"], item["ci_high"], item["p"] = float(m22p.params[1]), float(c22[0]), float(c22[1]), float(m22p.pvalues[1])
        elif item["id"] == "M07":
            item["est"], item["ci_low"], item["ci_high"], item["p"] = p23["harm_share_did_pp"]["est"], p23["harm_share_did_pp"]["ci_low"], p23["harm_share_did_pp"]["ci_high"], p23["harm_share_did_pp"]["p"]
        elif item["id"] == "M09":
            item["est"], item["ci_low"], item["ci_high"], item["p"] = p23["harm_count_did_irr"]["irr"], p23["harm_count_did_irr"]["ci_low"], p23["harm_count_did_irr"]["ci_high"], p23["harm_count_did_irr"]["p"]
        elif item["id"] == "M12":
            d12 = im_c["nlqY_vs_lflNotY_imdrf_break_detach_harm"]
            item["est"], item["ci_low"], item["ci_high"], item["p"] = _exact_or(d12), d12["ci_low"], d12["ci_high"], d12["fisher_p"]
        elif item["id"] == "M13":
            d13 = im_c["nlqY_vs_lflNotY_imdrf_patient_burn_share"]
            item["est"], item["ci_low"], item["ci_high"], item["p"] = _exact_or(d13), d13["ci_low"], d13["ci_high"], d13["fisher_p"]
        elif item["id"] == "M15":
            d15 = im_c["knsNotY_vs_lflNotY_strict_thermal_harm"]
            item["est"], item["ci_low"], item["ci_high"], item["p"] = _exact_or(d15), d15["ci_low"], d15["ci_high"], d15["fisher_p"]
    ratios = [x for x in mv if x["metric"] in ("DiD OR", "OR", "aHR", "sHR", "Count Ratio")][::-1]
    adds = [x for x in mv if x["metric"] in ("DiD Δpp", "Slope Δpp/qtr")][::-1]

    def col_al(al):
        if "Significant" in al: return C_ORANGE
        if "Negative Control" in al or "Pre-Trend" in al: return C_SLATE
        if "Clock Audit" in al: return C_PURPLE
        if "Directionally" in al: return C_AMBER
        return C_BLUE

    lbl_r = {
        "M02": "M02 Full-Series DOE Quasi-Binom DiD (φ=27.8)",
        "M03": "M03 Date-Received Quasi-Binom DiD (φ=39.3)",
        "M08": "M08 Post-ASR 2023+ Quasi-Binom DiD (φ=7.9)",
        "M09": "M09 Post-ASR Paired Geom. Harm Ratio",
        "M10": "M10 Oncology-Explicit Subgroup DiD (ASR)",
        "M11": "M11 NLQ (Y) vs LFL Non-Y Overall Harm",
        "M12": "M12 NLQ (Y) vs LFL IMDRF Break/Detach Harm",
        "M13": "M13 NLQ (Y) vs LFL IMDRF Patient Burn Share",
        "M14": "M14 NUJ (Y) vs KNS Non-Y Overall Harm",
        "M15": "M15 KNS vs LFL Strict Thermal Harm",
        "M16": "M16 510(k) Recall: Reprocessed vs OEM",
        "M17": "M17 510(k) Direct Prior Predicate Cox",
        "M18": "M18 510(k) Upstream Ancestor Adj. Cox",
        "M19": "M19 Fine–Gray Ancestor: High-Risk sHR",
        "M20": "M20 Fine–Gray Ancestor: Admin Outcome",
        "M21": "M21 Andersen–Gill Recurrent: Ancestor",
        "M22": "M22 Time-Varying Direct Predicate HR",
        "M23": "M23 Linked-Lineage-Only Ancestor Cox",
        "M24": "M24 Lineage-Linkage Status Cox Check",
    }
    y1 = np.arange(len(ratios))
    ax1.axvline(1.0, color=C_SLATE, linestyle="--", linewidth=0.9, zorder=1)
    pill = dict(boxstyle="round,pad=0.08", facecolor="white", edgecolor="none", alpha=0.94)
    for yi, x in enumerate(ratios):
        col = col_al(x["alignment"])
        lo, hi, est = max(0.22, float(x["ci_low"])), min(22.0, float(x["ci_high"])), float(x["est"])
        ax1.plot([lo, hi], [yi, yi], color=col, linewidth=1.45, zorder=2)
        ax1.scatter([est], [yi], color=col, s=22, zorder=3, edgecolor="white", linewidth=0.35)
        x_txt = max(hi * 1.12, 1.12) if (hi < 1.08 and hi > 0.65) else hi * 1.10
        ax1.text(x_txt, yi, f"{est:.2f} ({fmt_p(x['p'])})", va="center", ha="left", fontsize=7.0, color="#1A202C", bbox=pill, zorder=4)
    ax1.set_xscale("log")
    ax1.set_xlim(0.24, 110.0)
    ax1.xaxis.set_major_locator(FixedLocator([0.5, 1, 2, 5, 10, 20]))
    ax1.xaxis.set_major_formatter(FuncFormatter(fmt_num))
    ax1.xaxis.set_minor_locator(FixedLocator([]))
    ax1.set_yticks(y1)
    ax1.set_yticklabels([lbl_r.get(x["id"], x["id"]) for x in ratios], fontsize=7.2)
    ax1.set_xlabel("Ratio Estimate (OR / aHR / sHR / Geom. Ratio, log scale)", fontsize=8.2)
    ax1.set_title("A  Ratio-Scale Multiverse Sensitivity (19 Specifications)", loc="left", fontsize=9.1, fontweight="bold", pad=6)

    y2 = np.arange(len(adds))
    ax2.axvline(0.0, color=C_SLATE, linestyle="--", linewidth=0.9, zorder=1)
    for yi, x in enumerate(adds):
        col = col_al(x["alignment"])
        lo, hi, est = float(x["ci_low"]), float(x["ci_high"]), float(x["est"])
        ax2.plot([lo, hi], [yi, yi], color=col, linewidth=1.7, zorder=2)
        ax2.scatter([est], [yi], color=col, s=26, zorder=3, edgecolor="white", linewidth=0.4)
        x_txt = max(hi + 0.35, 0.45)
        ax2.text(x_txt, yi, f"{est:+.2f} pp ({fmt_p(x['p'])})", va="center", ha="left", fontsize=7.1, color="#1A202C", fontweight="bold", bbox=pill, zorder=5)
    ax2.set_xlim(-14.5, 10.5)
    ax2.set_ylim(-0.6, len(adds) - 0.3)
    ax2.set_yticks(y2)
    lbl_a = {
        "M01": "M01 Full 2012–26 Post-C2 HAC",
        "M04": "M04 Clean Pre-Rule Paired Trend",
        "M05": "M05 Post-ASR Oct 2021 HAC",
        "M06": "M06 Post-ASR 180d (2022Q3+)",
        "M07": "M07 Post-ASR 2023Q1+ HAC",
    }
    ax2.set_yticklabels([lbl_a.get(x["id"], x["id"]) for x in adds], fontsize=7.3)
    ax2.set_xlabel("Additive Newey–West HAC DiD / Pre-Trend Estimate (Percentage Points)", fontsize=8.2)
    ax2.set_title("B  Additive HAC DiD & Clean Pre-Rule Pre-Trend (5 Specifications)", loc="left", fontsize=9.1, fontweight="bold", pad=6)

    leg_h = [
        Line2D([0], [0], color=C_ORANGE, marker="o", ms=4.5, lw=1.5, label="Significant (P < 0.05)"),
        Line2D([0], [0], color=C_AMBER, marker="o", ms=4.5, lw=1.5, label="Directionally consistent (NS)"),
        Line2D([0], [0], color=C_SLATE, marker="o", ms=4.5, lw=1.5, label="Pre-Trend / Secondary Check (NS)"),
        Line2D([0], [0], color=C_BLUE, marker="o", ms=4.5, lw=1.5, label="NS / Attenuated / Divergent"),
        Line2D([0], [0], color=C_PURPLE, marker="o", ms=4.5, lw=1.5, label="Overdispersed Clock Audit (NS)"),
    ]
    fig.legend(handles=leg_h, loc="lower center", ncol=3, bbox_to_anchor=(0.51, 0.012), frameon=True, facecolor="white", edgecolor=C_LIGHT, fontsize=7.0)
    fig.suptitle("Supplementary Figure S2: 24-Specification Multiverse Sensitivity Matrix",
                 fontsize=9.8, fontweight="bold", x=0.52, y=0.968, color=C_NAVY)
    save_supp(fig, "Figure_S2")

    # --- S3: Ecosystem Census & Oncology-Annotated Profile ---
    fig = plt.figure(figsize=(7.4, 4.6), dpi=300)
    ax1 = fig.add_axes([0.19, 0.14, 0.30, 0.70])
    ax2 = fig.add_axes([0.66, 0.14, 0.31, 0.70])

    short_labels = {
        "GDW": "GDW Staplers", "LFL": "LFL Ultrasonic OEM", "FZP": "FZP Vascular Clips",
        "KNS": "KNS Energy OEM", "GAG": "GAG Staplers (C-II)", "OCW": "OCW Approximators",
        "NLQ": "NLQ Reproc. Ultra.", "NUJ": "NUJ Reproc. Energy",
    }
    colors = {"GDW": C_NAVY, "GAG": C_BLUE, "LFL": C_TEAL, "FZP": C_SKY, "KNS": C_AMBER, "OCW": C_PURPLE, "NLQ": C_ORANGE, "NUJ": "#B83B5E"}
    rows = sorted(M["census_per_code"], key=lambda r: r["mdr_2003_rec"])
    y = np.arange(len(rows))
    ax1.barh(y, [r["mdr_2003_rec"] for r in rows], height=0.64, color=[colors[r["code"]] for r in rows], edgecolor="white", linewidth=0.5)
    ax1.set_xscale("log")
    ax1.set_xlim(300, 1.2e7)
    ax1.xaxis.set_major_locator(FixedLocator([1000, 10000, 100000, 1000000]))
    ax1.xaxis.set_major_formatter(FuncFormatter(lambda v, _: {1000: "1k", 10000: "10k", 100000: "100k", 1000000: "1M"}.get(int(round(v)), fmt_num(v))))
    ax1.xaxis.set_minor_locator(FixedLocator([]))
    ax1.set_yticks(y)
    ax1.set_yticklabels([short_labels[r["code"]] for r in rows], fontsize=7.5)
    ax1.set_xlabel("Post-2003 FDA MAUDE Entries (log)", fontsize=8.0)
    ax1.set_title("A  Post-2003 MAUDE Volume", loc="left", fontsize=9.0, fontweight="bold", pad=7)
    for yi, r in zip(y, rows):
        v = r["mdr_2003_rec"]
        ax1.text(v * 1.18, yi, f"{v:,} ({r['death_2003_rec']:,} D)", va="center", ha="left", fontsize=7.0, color="#1A202C")

    fs = M["forensic_strata"]
    groups = [
        ("KNS Energy OEM*", 100.0 * fs["KNS_oem_all"]["harm"] / fs["KNS_oem_all"]["total"], 100.0 * fs["KNS_oem_onco"]["harm"] / fs["KNS_oem_onco"]["total"]),
        ("OCW Approximators", next(r["harm_2003_rec_pct"] for r in M["census_per_code"] if r["code"] == "OCW"), 100.0 * fs["OCW_onco"]["harm"] / fs["OCW_onco"]["total"]),
        ("GDW+GAG Staplers", 100.0 * fs["STAP_all_2003_2026"]["harm"] / fs["STAP_all_2003_2026"]["total"], 100.0 * fs["STAP_oncology_explicit"]["harm"] / fs["STAP_oncology_explicit"]["total"]),
        ("NUJ Reproc. Energy", 100.0 * fs["NUJ_reproc_all"]["harm"] / fs["NUJ_reproc_all"]["total"], 100.0 * fs["NUJ_reproc_onco"]["harm"] / fs["NUJ_reproc_onco"]["total"]),
        ("NLQ Reproc. Ultra.", 100.0 * fs["NLQ_reproc_all"]["harm"] / fs["NLQ_reproc_all"]["total"], 100.0 * fs["NLQ_reproc_onco"]["harm"] / fs["NLQ_reproc_onco"]["total"]),
        ("FZP Vascular Clips", next(r["harm_2003_rec_pct"] for r in M["census_per_code"] if r["code"] == "FZP"), 100.0 * fs["FZP_onco"]["harm"] / fs["FZP_onco"]["total"]),
        ("LFL Ultrasonic OEM*", 100.0 * fs["LFL_oem_all"]["harm"] / fs["LFL_oem_all"]["total"], 100.0 * fs["LFL_oem_onco"]["harm"] / fs["LFL_oem_onco"]["total"]),
    ][::-1]
    y2 = np.arange(len(groups))
    h = 0.34
    ax2.barh(y2 - h / 2, [g[1] for g in groups], height=h, color=C_SKY, edgecolor="white", linewidth=0.4, label="All Post-2003 Reports")
    ax2.barh(y2 + h / 2, [g[2] for g in groups], height=h, color=C_ORANGE, edgecolor="white", linewidth=0.4, label="Oncology-Explicit")
    ax2.set_yticks(y2)
    ax2.set_yticklabels([g[0] for g in groups], fontsize=7.5)
    ax2.set_xlim(0, 110)
    ax2.set_xlabel("Reported Harm Proportion (%)", fontsize=8.0)
    ax2.set_title("B  Overall vs Oncology-Explicit", loc="left", fontsize=9.0, fontweight="bold", pad=7)
    for yi, (_, u, o) in zip(y2, groups):
        ax2.text(u + 1.5, yi - h / 2, f"{u:.1f}%", va="center", ha="left", fontsize=7.0, color=C_NAVY)
        ax2.text(o + 1.5, yi + h / 2, f"{o:.1f}%", va="center", ha="left", fontsize=7.0, color="#9A3412", fontweight="bold")
    ax2.legend(loc="lower right", frameon=True, facecolor="white", edgecolor=C_LIGHT, fontsize=7.0)
    fig.suptitle("Supplementary Figure S3: Eight-Code MAUDE Census & Oncology-Explicit Profile",
                 fontsize=9.6, fontweight="bold", x=0.52, y=0.96, color=C_NAVY)
    save_supp(fig, "Figure_S3")

    # --- S4: 510(k) Competing-Risks CIF & 8 Primary Adjusted Survival Models (FIXED two-sided perm P = 0.029!) ---
    fig = plt.figure(figsize=(7.5, 6.8), dpi=300)
    ax1 = fig.add_axes([0.105, 0.545, 0.86, 0.34])
    ax2 = fig.add_axes([0.40, 0.08, 0.565, 0.36])

    def compute_aj_cif(df_g, target_code):
        d = df_g.sort_values("time_cr_years")
        times = np.sort(d["time_cr_years"].unique())
        t_out, cif_out = [0.0], [0.0]
        S, cif = 1.0, 0.0
        for t in times:
            if t > 15.0: break
            at_risk = int((d["time_cr_years"] >= t).sum())
            if at_risk <= 0: break
            d_all = int(((d["time_cr_years"] == t) & (d["status_cr"] > 0)).sum())
            d_k = int(((d["time_cr_years"] == t) & (d["status_cr"] == target_code)).sum())
            if d_k > 0: cif += S * (d_k / at_risk)
            if d_all > 0: S *= (1.0 - d_all / at_risk)
            t_out.append(t); cif_out.append(cif * 100.0)
        t_out.append(15.0); cif_out.append(cif * 100.0)
        return np.array(t_out), np.array(cif_out)

    df_exp = SURV_DF[SURV_DF["anc_recalled_prior"] == 1]
    df_un = SURV_DF[SURV_DF["anc_recalled_prior"] == 0]
    t1, c1 = compute_aj_cif(df_exp, 1)
    t0, c0 = compute_aj_cif(df_un, 1)
    ta1, ca1 = compute_aj_cif(df_exp, 2)
    ta0, ca0 = compute_aj_cif(df_un, 2)

    ax1.step(t1, c1, where="post", color=C_ORANGE, linewidth=1.75, label=f"Prior-Recalled Upstream Ancestor: High-Clinical-Risk (n = {len(df_exp)})")
    ax1.step(t0, c0, where="post", color=C_BLUE, linewidth=1.55, label=f"Clean Upstream Ancestor: High-Clinical-Risk (n = {len(df_un)})")
    ax1.step(ta1, ca1, where="post", color=C_AMBER, linestyle="--", linewidth=1.15, label="Prior-Recalled Ancestor: Admin/Labeling Outcome")
    ax1.step(ta0, ca0, where="post", color=C_SLATE, linestyle=":", linewidth=1.15, label="Clean Ancestor: Admin/Labeling Outcome")

    fg_hr = M["survival_510k"]["r_survival"]["fg_anc_highrisk"]
    fg_ad = M["survival_510k"]["r_survival"]["fg_anc_admin"]
    perm_p = M["survival_510k"]["permutation_placebo_1000"]["ancestor"]["p_perm_two_sided"]
    ax1.set_xlim(0, 15.2)
    ax1.set_ylim(0, 32.5)
    ax1.set_xlabel("Years Since 510(k) Clearance (Post-2003, Zero Future Leakage)", fontsize=8.4)
    ax1.set_ylabel("Cumulative Recall Incidence (%)", fontsize=8.4)
    ax1.set_title("A  Aalen–Johansen Competing-Risks Cumulative Recall Incidence", loc="left", fontsize=9.2, fontweight="bold", pad=7)
    ax1.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=C_LIGHT, framealpha=0.96, fontsize=7.3)
    st_txt = (
        f"High-Risk 10-yr CIF: {fg_hr['cif10_exp']*100:.1f}% vs {fg_hr['cif10_unexp']*100:.1f}%\n"
        f"Fine–Gray sHR = {fg_hr['shr']:.2f} (P = {fg_hr['p']:.3f}; Gray P = {fg_hr['gray_p']:.3f})\n"
        f"Clustered Cox aHR = 1.60 (P = 0.19; 156 mfr clusters)\n"
        f"Unclustered 2-sided Perm. Log-Rank P = {perm_p:.3f} (descriptive)\n"
        f"Admin Outcome sHR = {fg_ad['shr']:.2f} (P = {fg_ad['p']:.2f})"
    )
    ax1.text(14.9, 3.2, st_txt, ha="right", va="bottom", fontsize=7.0, color="#1A202C",
             bbox=dict(boxstyle="round,pad=0.30", facecolor="white", edgecolor=C_NAVY, linewidth=0.75, alpha=0.96))

    rs = M["survival_510k"]["r_survival"]
    s_items = [
        ("Upstream Ancestor: Linked-Only Cox", rs["cox_anc_linked"]["hr"], rs["cox_anc_linked"]["ci_low"], rs["cox_anc_linked"]["ci_high"], rs["cox_anc_linked"]["p"], C_ORANGE),
        ("Upstream Ancestor: Fine–Gray High-Risk", rs["fg_anc_highrisk"]["shr"], rs["fg_anc_highrisk"]["ci_low"], rs["fg_anc_highrisk"]["ci_high"], rs["fg_anc_highrisk"]["p"], C_ORANGE),
        ("Upstream Ancestor: Adj. Clustered Cox", rs["cox_anc_adj"]["hr"], rs["cox_anc_adj"]["ci_low"], rs["cox_anc_adj"]["ci_high"], rs["cox_anc_adj"]["p"], C_ORANGE),
        ("Upstream Ancestor: AG Recurrent", rs["ag_anc"]["hr"], rs["ag_anc"]["ci_low"], rs["ag_anc"]["ci_high"], rs["ag_anc"]["p"], C_AMBER),
        ("Upstream Ancestor: Admin Outcome", rs["fg_anc_admin"]["shr"], rs["fg_anc_admin"]["ci_low"], rs["fg_anc_admin"]["ci_high"], rs["fg_anc_admin"]["p"], C_SLATE),
        ("Direct Predicate: Adj. Clustered Cox", rs["cox_direct_adj"]["hr"], rs["cox_direct_adj"]["ci_low"], rs["cox_direct_adj"]["ci_high"], rs["cox_direct_adj"]["p"], C_BLUE),
        ("Reprocessed (NLQ+NUJ) vs OEM 510(k)", rs["cox_reproc_510k"]["hr"], rs["cox_reproc_510k"]["ci_low"], rs["cox_reproc_510k"]["ci_high"], rs["cox_reproc_510k"]["p"], C_TEAL),
        ("Lineage-Linkage Status Cox Check", rs["cox_linkage_bias"]["hr"], rs["cox_linkage_bias"]["ci_low"], rs["cox_linkage_bias"]["ci_high"], rs["cox_linkage_bias"]["p"], C_SLATE),
    ][::-1]
    ys = np.arange(len(s_items))
    ax2.axvline(1.0, color=C_SLATE, linestyle="--", linewidth=0.9, zorder=1)
    for yi, (lbl, hr, lo, hi, pv, col) in enumerate(s_items):
        ax2.plot([lo, hi], [yi, yi], color=col, linewidth=1.6, zorder=2)
        ax2.scatter([hr], [yi], color=col, s=26, zorder=3, edgecolor="white", linewidth=0.4)
        p_str = f"P={pv:.3f}" if (0.01 <= pv < 0.10) else fmt_p(pv)
        ax2.text(hi * 1.09, yi, f"{hr:.2f} ({lo:.2f}–{hi:.2f}, {p_str})", va="center", ha="left", fontsize=7.3, color="#1A202C")
    ax2.set_xscale("log")
    ax2.set_xlim(0.22, 42.0)
    ax2.xaxis.set_major_locator(FixedLocator([0.25, 0.5, 1, 2, 4, 8]))
    ax2.xaxis.set_major_formatter(FuncFormatter(fmt_num))
    ax2.xaxis.set_minor_locator(FixedLocator([]))
    ax2.set_yticks(ys)
    ax2.set_yticklabels([x[0] for x in s_items], fontsize=7.5)
    ax2.set_xlabel("Hazard / Subdistribution Hazard Ratio (95% CI, log scale)", fontsize=8.4)
    ax2.set_title("B  Eight Primary Adjusted 510(k) Recall Survival Models (N = 605, 108 Events)", loc="left", fontsize=9.0, fontweight="bold", pad=7)
    fig.suptitle("Supplementary Figure S4: Time-Anchored 510(k) Predicate-Chain Survival Analysis",
                 fontsize=9.8, fontweight="bold", x=0.52, y=0.968, color=C_NAVY)
    save_supp(fig, "Figure_S4")


if __name__ == "__main__":
    make_figure_1()
    make_figure_2()
    make_figure_3()
    make_supp_figures()
    print("[DONE] All 3 Main Figures + 4 Supplementary Figures regenerated in pure Times New Roman!")
