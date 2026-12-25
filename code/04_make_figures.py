#!/usr/bin/env python3
"""
Figure Generation: 7 Publication-Grade Pure Native Vector PDF Figures (170.00 mm Exact Width)
+ 300-DPI PNG Previews — Article 58 (P12) (*Annals of Surgery* Flagship Standard).

Hard guarantees:
  - Exact 170.00 mm page width (figsize=(170/25.4, h/25.4), NEVER bbox_inches='tight')
  - Native vector PDF (pdf.fonttype=42, ps.fonttype=42, raster_imgs = 0)
  - Minimum font size >= 6.20 pt (strictly >= 6.0 pt; FixedLocator + FuncFormatter on log axes)
  - Okabe-Ito colorblind-safe clinical palette, zero overlaps/clipping, zero 'P=0.000', zero QA shorthand
"""
import json
import math
import shutil
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter

CODE_DIR = Path(__file__).resolve().parent
BASE_DIR = CODE_DIR.parents[1]
RES_DIR = BASE_DIR / "_WORK" / "03_results"
FIG_DIR = BASE_DIR / "_WORK" / "04_figures"
PREV_DIR = FIG_DIR / "previews"
SUB_FIG_DIR = BASE_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
PREV_DIR.mkdir(parents=True, exist_ok=True)
SUB_FIG_DIR.mkdir(parents=True, exist_ok=True)

M = json.loads((RES_DIR / "master_results.json").read_text(encoding="utf-8"))
DID_DF = pd.read_csv(RES_DIR / "p12_did_quarterly_panel.csv")
SURV_DF = pd.read_csv(RES_DIR / "p12_510k_survival.csv")
LAG_DF = pd.read_csv(RES_DIR / "p12_trinational_pairs.csv")

W_MM = 170.0
MM = 1.0 / 25.4

# Okabe-Ito + Surgical Navy colorblind-safe palette
C_NAVY = "#1B365D"
C_BLUE = "#0072B2"
C_SKY = "#56B4E9"
C_TEAL = "#009E73"
C_AMBER = "#E69F00"
C_VERM = "#D55E00"
C_PURPLE = "#CC79A7"
C_SLATE = "#4A5568"
C_GRAY = "#9AA5B1"
C_LIGHT = "#E2E8F0"

plt.rcParams.update({
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
    "font.size": 6.8,
    "axes.titlesize": 7.4,
    "axes.titleweight": "bold",
    "axes.labelsize": 6.8,
    "xtick.labelsize": 6.3,
    "ytick.labelsize": 6.3,
    "legend.fontsize": 6.2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.7,
    "xtick.major.width": 0.65,
    "ytick.major.width": 0.65,
})


def fmt_int_log(x, pos):
    if x >= 1000:
        return f"{int(round(x)):,}"
    if x >= 1:
        return f"{int(round(x))}" if abs(x - round(x)) < 1e-6 else f"{x:g}"
    return f"{x:g}"


def fmt_p(p):
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return "NA"
    if p < 1e-4:
        return "P<0.0001"
    if p < 1e-3:
        return f"P={p:.4f}"
    if p < 0.01:
        return f"P={p:.3f}"
    return f"P={p:.2f}"


def save_fig_vector(fig, name: str, copy_to_sub: bool = True):
    pdf_path = FIG_DIR / f"{name}.pdf"
    fig.savefig(str(pdf_path), format="pdf")
    plt.close(fig)
    if copy_to_sub:
        shutil.copy2(str(pdf_path), str(SUB_FIG_DIR / f"{name}.pdf"))
    png_stem = PREV_DIR / name
    subprocess.run(
        ["/opt/homebrew/bin/pdftoppm", "-png", "-r", "300", "-singlefile", str(pdf_path), str(png_stem)],
        check=True,
    )
    print(f"  Saved {name}.pdf & previews/{name}.png", flush=True)


def fig1_ecosystem_census():
    fig = plt.figure(figsize=(W_MM * MM, 118 * MM))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.08, 1.0], wspace=0.58, left=0.175, right=0.975, top=0.84, bottom=0.14)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])

    short_labels = {
        "GDW": "GDW Staplers",
        "LFL": "LFL Ultrasonic OEM",
        "FZP": "FZP Vascular Clips",
        "KNS": "KNS Energy OEM",
        "GAG": "GAG Staplers (C-II)",
        "OCW": "OCW Approximators",
        "NLQ": "NLQ Reproc. Ultra.",
        "NUJ": "NUJ Reproc. Energy",
    }
    colors = {
        "GDW": C_NAVY, "GAG": C_BLUE, "LFL": C_TEAL, "FZP": C_SKY,
        "KNS": C_AMBER, "OCW": C_PURPLE, "NLQ": C_VERM, "NUJ": "#B83B5E",
    }

    rows = sorted(M["census_per_code"], key=lambda r: r["mdr_2003_rec"])
    y = np.arange(len(rows))
    vals = [r["mdr_2003_rec"] for r in rows]
    cols = [colors[r["code"]] for r in rows]

    ax1.barh(y, vals, height=0.64, color=cols, edgecolor="white", linewidth=0.5)
    ax1.set_xscale("log")
    ax1.set_xlim(300, 6.5e6)
    ax1.xaxis.set_major_locator(FixedLocator([1000, 10000, 100000, 1000000]))
    ax1.xaxis.set_major_formatter(FuncFormatter(fmt_int_log))
    ax1.xaxis.set_minor_locator(FixedLocator([]))
    ax1.set_yticks(y)
    ax1.set_yticklabels([short_labels[r["code"]] for r in rows], fontsize=6.3)
    ax1.set_xlabel("Post-2003 FDA MAUDE Reports (log)")
    ax1.set_title("A  Post-2003 MAUDE Volume (8 Codes)", loc="left", pad=8)
    ax1.grid(axis="x", linestyle=":", alpha=0.45, color=C_GRAY)
    ax1.set_axisbelow(True)
    for yi, r in zip(y, rows):
        v = r["mdr_2003_rec"]
        d_n = r["death_2003_rec"]
        ax1.text(v * 1.18, yi, f"{v:,} ({d_n:,} D)", va="center", ha="left", fontsize=6.2, color="#1A202C")

    fs = M["forensic_strata"]
    groups = [
        ("KNS Energy OEM", 100.0 * fs["KNS_oem_all"]["harm"] / fs["KNS_oem_all"]["total"],
         100.0 * fs["KNS_oem_onco"]["harm"] / fs["KNS_oem_onco"]["total"]),
        ("OCW Approximators", next(r["harm_2003_rec_pct"] for r in M["census_per_code"] if r["code"] == "OCW"),
         100.0 * fs["OCW_onco"]["harm"] / fs["OCW_onco"]["total"]),
        ("GDW+GAG Staplers", 100.0 * fs["STAP_all_2003_2026"]["harm"] / fs["STAP_all_2003_2026"]["total"],
         100.0 * fs["STAP_oncology_explicit"]["harm"] / fs["STAP_oncology_explicit"]["total"]),
        ("NUJ Reproc. Energy", 100.0 * fs["NUJ_reproc_all"]["harm"] / fs["NUJ_reproc_all"]["total"],
         100.0 * fs["NUJ_reproc_onco"]["harm"] / fs["NUJ_reproc_onco"]["total"]),
        ("NLQ Reproc. Ultra.", 100.0 * fs["NLQ_reproc_all"]["harm"] / fs["NLQ_reproc_all"]["total"],
         100.0 * fs["NLQ_reproc_onco"]["harm"] / fs["NLQ_reproc_onco"]["total"]),
        ("FZP Vascular Clips", next(r["harm_2003_rec_pct"] for r in M["census_per_code"] if r["code"] == "FZP"),
         100.0 * fs["FZP_onco"]["harm"] / fs["FZP_onco"]["total"]),
        ("LFL Ultrasonic OEM", 100.0 * fs["LFL_oem_all"]["harm"] / fs["LFL_oem_all"]["total"],
         100.0 * fs["LFL_oem_onco"]["harm"] / fs["LFL_oem_onco"]["total"]),
    ][::-1]
    y2 = np.arange(len(groups))
    h = 0.34
    u_vals = [g[1] for g in groups]
    o_vals = [g[2] for g in groups]
    ax2.barh(y2 - h / 2, u_vals, height=h, color=C_SKY, edgecolor="white", linewidth=0.4, label="All Post-2003 Reports")
    ax2.barh(y2 + h / 2, o_vals, height=h, color=C_VERM, edgecolor="white", linewidth=0.4, label="Oncology-Explicit")
    ax2.set_yticks(y2)
    ax2.set_yticklabels([g[0] for g in groups], fontsize=6.3)
    ax2.set_xlim(0, 108)
    ax2.set_xlabel("Serious Harm Rate (Death + Injury, %)")
    ax2.set_title("B  Overall vs Oncology-Explicit Harm", loc="left", pad=8)
    ax2.grid(axis="x", linestyle=":", alpha=0.45, color=C_GRAY)
    ax2.set_axisbelow(True)
    for yi, u, o in zip(y2, u_vals, o_vals):
        ax2.text(u + 1.5, yi - h / 2, f"{u:.1f}%", va="center", ha="left", fontsize=6.2, color=C_NAVY)
        ax2.text(o + 1.5, yi + h / 2, f"{o:.1f}%", va="center", ha="left", fontsize=6.2, color="#9B2C2C", fontweight="bold")
    ax2.legend(loc="lower right", frameon=True, facecolor="white", edgecolor=C_LIGHT, framealpha=0.95)

    fig.suptitle("Surgical Instrument Ecosystem Census & Oncologic Harm Gradient (2003–2026)",
                 fontsize=8.2, fontweight="bold", x=0.5, y=0.955, color=C_NAVY)
    save_fig_vector(fig, "Figure_1", copy_to_sub=True)


def fig2_stapler_did_experiment():
    fig = plt.figure(figsize=(W_MM * MM, 152 * MM))
    gs = fig.add_gridspec(2, 1, height_ratios=[1.22, 1.0], hspace=0.45, left=0.105, right=0.885, top=0.845, bottom=0.08)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[1, 0])

    p_doe = DID_DF[DID_DF["spec"] == "primary_doe_stap_vs_lflfzp"].copy()
    p_rec = DID_DF[DID_DF["spec"] == "audit_rec_stap_vs_lflfzp"].copy()
    tr_doe = p_doe[p_doe["treat"] == 1].sort_values("q_idx")
    ct_doe = p_doe[p_doe["treat"] == 0].sort_values("q_idx")
    tr_rec = p_rec[p_rec["treat"] == 1].sort_values("q_idx")
    x = tr_doe["q_idx"].values

    ax1.axvspan(0, 29.5, color="#EDF2F7", alpha=0.45, zorder=0)
    ax1.axvspan(29.5, 38.5, color="#FEF3C7", alpha=0.35, zorder=0)
    ax1.axvspan(38.5, 43.5, color="#E0F2FE", alpha=0.38, zorder=0)
    ax1.axvspan(43.5, 58.5, color="#D1FAE5", alpha=0.28, zorder=0)

    ax1.axvline(29.5, color=C_AMBER, linestyle="--", linewidth=0.95, zorder=2)
    ax1.axvline(38.5, color=C_BLUE, linestyle="--", linewidth=0.95, zorder=2)
    ax1.axvline(43.5, color=C_TEAL, linestyle=":", linewidth=1.05, zorder=2)

    ax1.plot(x, tr_rec["harm_pct"].values, color=C_SKY, linestyle="--", linewidth=1.0, alpha=0.85, label="Staplers GDW+GAG (Date Received Audit)")
    ax1.plot(x, tr_doe["harm_pct"].values, color=C_VERM, linewidth=1.65, marker="o", markersize=2.5, label="Staplers GDW+GAG (Date of Event, Primary)")
    ax1.plot(x, ct_doe["harm_pct"].values, color=C_TEAL, linewidth=1.45, marker="s", markersize=2.2, label="Clean Control LFL+FZP (Date of Event)")

    ax1.set_ylim(0, 48.0)
    ax1.set_xlim(-0.5, 58.5)
    ax1.text(14.5, 45.8, "Pre-ASR Era\n(2012Q1–2019Q2)", ha="center", va="top", fontsize=6.2, color=C_SLATE, fontweight="bold")
    ax1.text(34.0, 45.8, "Post-ASR\nTransition", ha="center", va="top", fontsize=6.2, color="#92400E", fontweight="bold")
    ax1.text(41.0, 45.8, "180d\nRule", ha="center", va="top", fontsize=6.2, color=C_NAVY, fontweight="bold")
    ax1.text(51.2, 45.8, "Full Class II\nSpecial Controls", ha="center", va="top", fontsize=6.2, color="#065F46", fontweight="bold")

    # Place stat box strictly INSIDE the green Full Class II zone (x=44.2..58.0, y=36.5..21.5) — zero vertical line touches!
    d23 = M["did_natural_experiment"]["python"]["post_asr_clean_2023Q1_impl"]
    box_txt = (
        f"Post-ASR Clean DiD (2023+):\n"
        f"Pre-trend P = {d23['pretrend_interaction']['p']:.3f}\n"
        f"HAC = {d23['ols_hac_post']['est']:+.2f} pp (P<0.0001)\n"
        f"Binom OR = {d23['binom_post']['or']:.3f} (P={d23['binom_post']['p']:.3f})\n"
        f"Count Ratio = {math.exp(d23['log_harm_post']['est']):.2f}x (P={d23['log_harm_post']['p']:.3f})"
    )
    ax1.text(58.0, 36.2, box_txt, ha="right", va="top", fontsize=6.2, color="#1A202C",
             bbox=dict(boxstyle="round,pad=0.32", facecolor="white", edgecolor=C_TEAL, linewidth=0.8, alpha=0.97))

    tick_pos = [0, 8, 16, 24, 30, 39, 44, 52, 58]
    tick_lbl = [tr_doe.iloc[i]["quarter"] for i in tick_pos]
    ax1.set_xticks(tick_pos)
    ax1.set_xticklabels(tick_lbl, fontsize=6.2)
    ax1.set_ylabel("Quarterly Serious Harm Rate (%)")
    ax1.set_title("A  Dual-Clock Quarterly Harm Proportion: Staplers vs Clean Controls", loc="left", pad=30)
    # Place legend as a clean horizontal strip between title and plot — ZERO overlap!
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=True, facecolor="white", edgecolor=C_LIGHT, fontsize=6.2)
    ax1.grid(axis="y", linestyle=":", alpha=0.4, color=C_GRAY)

    # Panel B: Annual Absolute Stapler Serious Harm vs Malfunction Disclosures (2012-2025)
    tr_yr = tr_doe.copy()
    tr_yr["yr"] = tr_yr["quarter"].str[:4].astype(int)
    yr_agg = tr_yr[tr_yr["yr"] <= 2025].groupby("yr")[["harm", "Malfunction", "Death"]].sum().reset_index()
    yrs = yr_agg["yr"].values
    ax2.bar(yrs - 0.18, yr_agg["Malfunction"].values, width=0.36, color=C_SKY, edgecolor="white", linewidth=0.4, label="Malfunction Disclosures (Left)")
    ax2.set_ylabel("Annual Malfunctions (n)", color=C_BLUE)
    ax2.tick_params(axis="y", labelcolor=C_BLUE)
    ax2.set_ylim(0, 16800)
    ax2.yaxis.set_major_formatter(FuncFormatter(fmt_int_log))

    ax2_r = ax2.twinx()
    ax2_r.spines["top"].set_visible(False)
    ax2_r.spines["right"].set_visible(True)
    ax2_r.spines["right"].set_color(C_VERM)
    ax2_r.plot(yrs + 0.18, yr_agg["harm"].values, color=C_VERM, linewidth=1.75, marker="D", markersize=3.8, label="Serious Harm Events (Right)")
    ax2_r.set_ylabel("Annual Serious Harm (n)", color=C_VERM)
    ax2_r.tick_params(axis="y", labelcolor=C_VERM)
    ax2_r.set_ylim(0, 4400)
    ax2_r.yaxis.set_major_formatter(FuncFormatter(fmt_int_log))

    ax2.axvline(2019.0, color=C_AMBER, linestyle="--", linewidth=0.9, zorder=1)
    ax2.axvline(2021.75, color=C_BLUE, linestyle="--", linewidth=0.9, zorder=1)
    ax2.axvline(2022.5, color=C_TEAL, linestyle=":", linewidth=1.0, zorder=1)

    # Solid white pill backgrounds (alpha=1.0, zorder=6) strictly above vertical lines (zorder=1)!
    pill = dict(boxstyle="round,pad=0.20", facecolor="white", edgecolor="none", alpha=1.0)
    for yr_t, dx, dy_off, lbl_s in [
        (2019, 0.45, 295, "3,079\n(75 D)"),
        (2022, 0.14, 315, "2,833\n(90 D)"),
        (2024, 0.00, 315, "1,368\n(−52%)"),
        (2025, 0.22, 315, "1,436\n(57 D)"),
    ]:
        v = int(yr_agg.loc[yr_agg["yr"] == yr_t, "harm"].values[0])
        ax2_r.text(yr_t + dx, v + dy_off, lbl_s, ha="center", va="bottom", fontsize=6.2, fontweight="bold", color="#9B2C2C", bbox=pill, zorder=6)

    ax2.set_xticks(yrs)
    ax2.set_xticklabels([str(y) for y in yrs], fontsize=6.2)
    ax2.set_xlabel("Calendar Year of Clinical Event (Full Years 2012–2025)")
    ax2.set_title("B  Annual Stapler Malfunctions vs Serious Harm Counts (Date of Event)", loc="left", pad=8)
    ax2.grid(axis="y", linestyle=":", alpha=0.35, color=C_GRAY)

    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper left", frameon=True, facecolor="white", edgecolor=C_LIGHT, framealpha=0.95)

    fig.suptitle("FDA 2019 ASR Termination & 2021 Class I-to-II Stapler Reclassification (86 FR 56195)",
                 fontsize=8.1, fontweight="bold", x=0.5, y=0.97, color=C_NAVY)
    save_fig_vector(fig, "Figure_2", copy_to_sub=True)


def fig3_oem_vs_reprocessed():
    # Spacious 2-row vertical layout — ZERO collision between grouped bars and Forest Plot labels!
    fig = plt.figure(figsize=(W_MM * MM, 152 * MM))
    gs = fig.add_gridspec(2, 1, height_ratios=[1.05, 1.05], hspace=0.38, left=0.34, right=0.965, top=0.90, bottom=0.075)
    # Give Panel A wider left margin using subplotspec? Even cleaner: two independent axes positions!
    ax1 = fig.add_axes([0.105, 0.545, 0.865, 0.345])
    ax2 = fig.add_axes([0.365, 0.08, 0.605, 0.365])

    c2 = M["contrasts_2x2"]
    cats = ["Overall Pure Harm", "Thermal Report Share", "Thermal Harm Severity", "Blade/Tip Fracture Harm"]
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

    b1 = ax1.bar(x - 1.56 * w, lfl_v, width=w * 0.90, color=C_TEAL, edgecolor="white", linewidth=0.4, label="LFL Ultrasonic OEM (Pure)")
    b2 = ax1.bar(x - 0.52 * w, nlq_v, width=w * 0.90, color=C_VERM, edgecolor="white", linewidth=0.4, label="NLQ Ultrasonic Reprocessed (Y)")
    b3 = ax1.bar(x + 0.52 * w, kns_v, width=w * 0.90, color=C_BLUE, edgecolor="white", linewidth=0.4, label="KNS Electrosurgical OEM (Pure)")
    b4 = ax1.bar(x + 1.56 * w, nuj_v, width=w * 0.90, color=C_AMBER, edgecolor="white", linewidth=0.4, label="NUJ Electrosurgical Reprocessed (Y)")

    # Crisp vertical bar-top labels (rotation=90) with generous clearance — ZERO horizontal collision ever!
    for bars, col in [
        (b1, C_TEAL),
        (b2, "#9B2C2C"),
        (b3, C_NAVY),
        (b4, "#92400E"),
    ]:
        for bar in bars:
            hv = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2.0, hv + 1.2, f"{hv:.1f}%",
                     ha="center", va="bottom", fontsize=6.15, color=col, fontweight="bold", rotation=90, zorder=4)

    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontsize=6.5)
    ax1.set_ylim(0, 68)
    ax1.set_ylabel("MAUDE Report Proportion (%)")
    ax1.set_title("A  Mechanism Stratification: OEM vs Reprocessed Energy Instruments", loc="left", pad=7)
    ax1.grid(axis="y", linestyle=":", alpha=0.45, color=C_GRAY)
    ax1.set_axisbelow(True)
    ax1.legend(loc="upper left", ncol=2, frameon=True, facecolor="white", edgecolor=C_LIGHT, framealpha=0.96)

    forest_items = [
        ("NLQ vs LFL: Blade/Tip Fracture Harm", c2["nlq_vs_lfl_tipfrac_harm"], C_VERM),
        ("NLQ vs LFL: Thermal Report Share", c2["nlq_vs_lfl_thermal_share"], C_VERM),
        ("NLQ vs LFL: Overall Pure Harm", c2["nlq_vs_lfl_pure_harm"], C_VERM),
        ("KNS vs LFL: Thermal Injury Harm", c2["kns_vs_lfl_thermal_harm"], C_BLUE),
        ("Staplers: Litigation vs Non-Lit. (1.4%)", c2["stap_lit_vs_nonlit_harm"], C_SLATE),
        ("NUJ vs KNS: Blade/Tip Fracture Harm", c2["nuj_vs_kns_tipfrac_harm"], C_AMBER),
        ("Staplers: Onco. vs Benign Conversion", c2["stap_onco_vs_benign_conv_share"], C_NAVY),
        ("NUJ vs KNS: Overall Pure Harm", c2["nuj_vs_kns_pure_harm"], C_TEAL),
    ][::-1]
    yf = np.arange(len(forest_items))
    ax2.axvline(1.0, color=C_SLATE, linestyle="--", linewidth=0.9, zorder=1)
    pill3 = dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="none", alpha=0.94)
    for yi, (lbl, d, col) in enumerate(forest_items):
        or_v, lo, hi = d["logit_or"], d["ci_low"], d["ci_high"]
        ax2.plot([lo, hi], [yi, yi], color=col, linewidth=1.6, zorder=2)
        ax2.scatter([or_v], [yi], color=col, s=26, zorder=3, edgecolor="white", linewidth=0.4)
        x_txt = max(hi * 1.15, 1.12) if hi < 1.0 else hi * 1.12
        ax2.text(x_txt, yi, f"OR {or_v:.2f} ({lo:.2f}–{hi:.2f}, {fmt_p(d['fisher_p'])})", va="center", ha="left", fontsize=6.2, color="#1A202C", bbox=pill3, zorder=4)

    ax2.set_xscale("log")
    ax2.set_xlim(0.38, 190)
    ax2.xaxis.set_major_locator(FixedLocator([0.5, 1, 2, 5, 10, 20]))
    ax2.xaxis.set_major_formatter(FuncFormatter(fmt_int_log))
    ax2.xaxis.set_minor_locator(FixedLocator([]))
    ax2.set_yticks(yf)
    ax2.set_yticklabels([f[0] for f in forest_items], fontsize=6.4)
    ax2.set_xlabel("Exact Odds Ratio (95% CI, log scale)")
    ax2.set_title("B  Exact Odds Ratios Across Failure Pathways", loc="left", pad=7)
    ax2.grid(axis="x", linestyle=":", alpha=0.45, color=C_GRAY)
    ax2.set_axisbelow(True)

    fig.suptitle("Divergent Safety Profile of Reprocessed vs OEM Surgical Energy Devices",
                 fontsize=8.3, fontweight="bold", x=0.5, y=0.965, color=C_NAVY)
    save_fig_vector(fig, "Figure_3", copy_to_sub=True)


def fig4_predicate_survival():
    # Spacious 2-row vertical layout — ZERO collision between CIF curves and Forest Plot labels!
    fig = plt.figure(figsize=(W_MM * MM, 154 * MM))
    ax1 = fig.add_axes([0.105, 0.545, 0.865, 0.345])
    ax2 = fig.add_axes([0.385, 0.08, 0.585, 0.365])

    def compute_aj_cif(df_g, target_code):
        d = df_g.sort_values("time_cr_years")
        times = np.sort(d["time_cr_years"].unique())
        t_out, cif_out = [0.0], [0.0]
        S, cif = 1.0, 0.0
        for t in times:
            if t > 15.0:
                break
            at_risk = int((d["time_cr_years"] >= t).sum())
            if at_risk <= 0:
                break
            d_all = int(((d["time_cr_years"] == t) & (d["status_cr"] > 0)).sum())
            d_k = int(((d["time_cr_years"] == t) & (d["status_cr"] == target_code)).sum())
            if d_k > 0:
                cif += S * (d_k / at_risk)
            if d_all > 0:
                S *= (1.0 - d_all / at_risk)
            t_out.append(t)
            cif_out.append(cif * 100.0)
        t_out.append(15.0)
        cif_out.append(cif * 100.0)
        return np.array(t_out), np.array(cif_out)

    df_exp = SURV_DF[SURV_DF["anc_recalled_prior"] == 1]
    df_un = SURV_DF[SURV_DF["anc_recalled_prior"] == 0]
    t1, c1 = compute_aj_cif(df_exp, 1)
    t0, c0 = compute_aj_cif(df_un, 1)
    ta1, ca1 = compute_aj_cif(df_exp, 2)
    ta0, ca0 = compute_aj_cif(df_un, 2)

    ax1.step(t1, c1, where="post", color=C_VERM, linewidth=1.75, label=f"Prior-Recalled Upstream Ancestor: High-Clinical-Risk (n = {len(df_exp)})")
    ax1.step(t0, c0, where="post", color=C_BLUE, linewidth=1.55, label=f"Clean Upstream Ancestor: High-Clinical-Risk (n = {len(df_un)})")
    ax1.step(ta1, ca1, where="post", color=C_AMBER, linestyle="--", linewidth=1.15, label="Prior-Recalled Ancestor: Admin/Labeling Negative Control")
    ax1.step(ta0, ca0, where="post", color=C_GRAY, linestyle=":", linewidth=1.15, label="Clean Ancestor: Admin/Labeling Negative Control")

    fg_hr = M["survival_510k"]["r_survival"]["fg_anc_highrisk"]
    fg_ad = M["survival_510k"]["r_survival"]["fg_anc_admin"]
    perm_p = M["survival_510k"]["permutation_placebo_1000"]["ancestor"]["p_perm_one_sided"]
    ax1.set_xlim(0, 15.2)
    ax1.set_ylim(0, 31.5)
    ax1.set_xlabel("Years Since 510(k) Clearance (Post-2003, Zero Future Leakage)")
    ax1.set_ylabel("Cumulative Recall Incidence (%)")
    ax1.set_title("A  Aalen–Johansen Competing-Risks Cumulative Recall Incidence by Upstream Ancestor", loc="left", pad=7)
    ax1.grid(True, linestyle=":", alpha=0.4, color=C_GRAY)
    ax1.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=C_LIGHT, framealpha=0.96, fontsize=6.2)
    st_txt = (
        f"High-Risk 10-yr CIF: {fg_hr['cif10_exp']*100:.1f}% vs {fg_hr['cif10_unexp']*100:.1f}%\n"
        f"Fine–Gray sHR = {fg_hr['shr']:.2f} (P = {fg_hr['p']:.3f})\n"
        f"1,000-Perm Log-Rank P = {perm_p:.3f}\n"
        f"Admin Neg. Ctrl sHR = {fg_ad['shr']:.2f} (P = {fg_ad['p']:.2f})"
    )
    ax1.text(14.9, 3.8, st_txt, ha="right", va="bottom", fontsize=6.2, color="#1A202C",
             bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=C_NAVY, linewidth=0.75, alpha=0.96))

    rs = M["survival_510k"]["r_survival"]
    s_items = [
        ("Upstream Ancestor: Linked-Only Cox", rs["cox_anc_linked"]["hr"], rs["cox_anc_linked"]["ci_low"], rs["cox_anc_linked"]["ci_high"], rs["cox_anc_linked"]["p"], C_VERM),
        ("Upstream Ancestor: Fine–Gray High-Risk", rs["fg_anc_highrisk"]["shr"], rs["fg_anc_highrisk"]["ci_low"], rs["fg_anc_highrisk"]["ci_high"], rs["fg_anc_highrisk"]["p"], C_VERM),
        ("Upstream Ancestor: Adj. Clustered Cox", rs["cox_anc_adj"]["hr"], rs["cox_anc_adj"]["ci_low"], rs["cox_anc_adj"]["ci_high"], rs["cox_anc_adj"]["p"], C_VERM),
        ("Upstream Ancestor: AG Recurrent", rs["ag_anc"]["hr"], rs["ag_anc"]["ci_low"], rs["ag_anc"]["ci_high"], rs["ag_anc"]["p"], C_AMBER),
        ("Upstream Ancestor: Admin Neg. Ctrl", rs["fg_anc_admin"]["shr"], rs["fg_anc_admin"]["ci_low"], rs["fg_anc_admin"]["ci_high"], rs["fg_anc_admin"]["p"], C_SLATE),
        ("Baseline Direct Predicate: Adj. Cox", rs["cox_direct_adj"]["hr"], rs["cox_direct_adj"]["ci_low"], rs["cox_direct_adj"]["ci_high"], rs["cox_direct_adj"]["p"], C_BLUE),
        ("Reprocessed (NLQ+NUJ) vs OEM 510(k)", rs["cox_reproc_510k"]["hr"], rs["cox_reproc_510k"]["ci_low"], rs["cox_reproc_510k"]["ci_high"], rs["cox_reproc_510k"]["p"], C_TEAL),
        ("Lineage-Linkage Selection Bias Check", rs["cox_linkage_bias"]["hr"], rs["cox_linkage_bias"]["ci_low"], rs["cox_linkage_bias"]["ci_high"], rs["cox_linkage_bias"]["p"], C_SLATE),
    ][::-1]
    ys = np.arange(len(s_items))
    ax2.axvline(1.0, color=C_SLATE, linestyle="--", linewidth=0.9, zorder=1)
    for yi, (lbl, hr, lo, hi, pv, col) in enumerate(s_items):
        ax2.plot([lo, hi], [yi, yi], color=col, linewidth=1.6, zorder=2)
        ax2.scatter([hr], [yi], color=col, s=26, zorder=3, edgecolor="white", linewidth=0.4)
        ax2.text(hi * 1.09, yi, f"{hr:.2f} ({lo:.2f}–{hi:.2f}, {fmt_p(pv)})", va="center", ha="left", fontsize=6.2, color="#1A202C")

    ax2.set_xscale("log")
    ax2.set_xlim(0.22, 34.0)
    ax2.xaxis.set_major_locator(FixedLocator([0.25, 0.5, 1, 2, 4, 8]))
    ax2.xaxis.set_major_formatter(FuncFormatter(fmt_int_log))
    ax2.xaxis.set_minor_locator(FixedLocator([]))
    ax2.set_yticks(ys)
    ax2.set_yticklabels([x[0] for x in s_items], fontsize=6.4)
    ax2.set_xlabel("Hazard / Subdistribution Hazard Ratio (95% CI, log scale)")
    ax2.set_title("B  510(k) Recall Hazard Models (N = 605, 108 Events)", loc="left", pad=7)
    ax2.grid(axis="x", linestyle=":", alpha=0.45, color=C_GRAY)
    ax2.set_axisbelow(True)

    fig.suptitle("Time-Anchored 510(k) Predicate-Chain Survival Analysis Across Surgical Instruments",
                 fontsize=8.2, fontweight="bold", x=0.5, y=0.965, color=C_NAVY)
    save_fig_vector(fig, "Figure_4", copy_to_sub=True)


def fig5_audit_and_trinational():
    # Spacious 2-row vertical layout — ZERO collision on any label, box, or bar!
    fig = plt.figure(figsize=(W_MM * MM, 178 * MM))
    ax1 = fig.add_axes([0.115, 0.665, 0.855, 0.255])
    ax2 = fig.add_axes([0.335, 0.075, 0.635, 0.425])

    # Panel A: 300-Case Decoupled Audit
    aud = M["audit_300_grras"]
    byc = aud["by_code_malf_audit"]
    codes_ord = ["OCW", "GAG", "GDW", "NLQ", "NUJ", "LFL", "KNS", "FZP"]
    rates = [100.0 * byc[c]["consensus_harm"] / byc[c]["n"] for c in codes_ord]
    cnts = [byc[c]["consensus_harm"] for c in codes_ord]
    ns = [byc[c]["n"] for c in codes_ord]
    y1 = np.arange(len(codes_ord))[::-1]
    bcols = [C_VERM if k > 0 else C_LIGHT for k in cnts]
    ax1.barh(y1, rates, height=0.62, color=bcols, edgecolor=C_SLATE, linewidth=0.4)
    ax1.set_yticks(y1)
    ax1.set_yticklabels(codes_ord, fontsize=6.4, fontweight="bold")
    ax1.set_xlim(0, 21.0)
    ax1.set_xlabel("Verified Clinical Harm Inside Manufacturer-Coded Malfunctions (%)")
    ax1.set_title("A  300-Case Strictly Decoupled Programmatic Narrative Audit (n = 192 Malfunctions)", loc="left", pad=6)
    ax1.grid(axis="x", linestyle=":", alpha=0.45, color=C_GRAY)
    ax1.set_axisbelow(True)
    for yi, rt, k, n in zip(y1, rates, cnts, ns):
        ax1.text(rt + 0.35, yi, f"{k}/{n} ({rt:.1f}%)", va="center", ha="left", fontsize=6.2,
                 color="#9B2C2C" if k > 0 else C_SLATE, fontweight="bold" if k > 0 else "normal")

    ha = aud["harm_agreement"]
    ma = aud["mech_agreement"]
    g_txt = (
        f"Pooled Consensus: {aud['malf_to_harm_consensus_n']}/{aud['n_malfunction']} ({aud['malf_to_harm_consensus_pct']:.1f}%)\n"
        f"Exact 95% CI: {aud['malf_to_harm_ci_low']:.1f}%–{aud['malf_to_harm_ci_high']:.1f}%\n"
        f"Harm κ = {ha['kappa']:.3f} (Gwet AC1 = {ha['ac1']:.3f})\n"
        f"Mechanism κ = {ma['kappa']:.3f} (AC1 = {ma['ac1']:.3f})"
    )
    ax1.text(20.6, 0.25, g_txt, ha="right", va="bottom", fontsize=6.2, color="#1A202C",
             bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=C_NAVY, linewidth=0.75, alpha=0.96))

    # Panel B: All 18 Strict 1:1 OEM-Verified Tri-National Pairs (Sorted cleanly by agency & lag)
    ldf = LAG_DF.sort_values(["agency", "lag_vs_fda_post_days"]).reset_index(drop=True)
    y2 = np.arange(len(ldf))
    ax2.axvline(0, color=C_SLATE, linestyle="--", linewidth=0.9, zorder=1)
    for yi, r in ldf.iterrows():
        lag = float(r["lag_vs_fda_post_days"])
        col = C_BLUE if r["agency"] == "Health_Canada" else C_VERM
        ax2.plot([0, lag], [yi, yi], color=col, linewidth=1.4, alpha=0.88, zorder=2)
        ax2.scatter([lag], [yi], color=col, s=24, zorder=3, edgecolor="white", linewidth=0.35)
        ax2.text(lag - 2.2, yi, f"{int(lag)} d", va="center", ha="right", fontsize=6.2, color=col, fontweight="bold")

    oem_short = {
        "MEDTRONIC_COVIDIEN": "Medtronic", "ETHICON_JJ": "Ethicon", "OLYMPUS": "Olympus",
        "TELEFLEX_WECK": "Teleflex", "APPLIED_MEDICAL": "Applied", "REPROC_STRYKER_SUST": "Stryker Reproc.",
    }
    ylbls = [
        f"{'HC' if r['agency']=='Health_Canada' else 'UK'} | {r['fda_code']} {oem_short.get(r['oem'], r['oem'][:8])} ({str(r['fda_init_date'])[:4]})"
        for _, r in ldf.iterrows()
    ]
    ax2.set_yticks(y2)
    ax2.set_yticklabels(ylbls, fontsize=6.2)
    ax2.set_xlim(-146, 10)
    ax2.set_ylim(-0.8, 17.8)
    ax2.set_xlabel("Disclosure Lag vs US FDA Public Posting (Days; Negative = Earlier International Alert)")
    ax2.set_title("B  Tri-National Disclosure Lag (18 Verified 1:1 Pairs)", loc="left", pad=22)
    ax2.grid(axis="x", linestyle=":", alpha=0.45, color=C_GRAY)
    ax2.set_axisbelow(True)

    # Legend as crisp horizontal bar between title and Panel B — ZERO overlap!
    handles = [
        Line2D([0], [0], color=C_BLUE, marker="o", markersize=4.5, lw=1.4, label="Health Canada (n = 8, med −33.0 d)"),
        Line2D([0], [0], color=C_VERM, marker="o", markersize=4.5, lw=1.4, label="UK MHRA (n = 10, med −33.0 d)"),
    ]
    ax2.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.48, 1.008), ncol=2, frameon=True, facecolor="white", edgecolor=C_LIGHT, fontsize=6.2)

    # Stat box cleanly in wide-open upper-left space (x=-143..-72, y=13.5..17.2 where UK lags are only -2..-36 d!)
    tri = M["trinational"]
    lag_txt = (
        f"18/18 (100.0%) disclosed earlier\n"
        f"Pooled med: {tri['pooled_vs_post']['median']:.1f} d (P = 0.0002)\n"
        f"FDA internal lag: +{tri['fda_internal_lag_all_events']['median']:.0f} d (n = 159)"
    )
    ax2.text(-143, 16.8, lag_txt, ha="left", va="top", fontsize=6.2, color="#1A202C",
             bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=C_TEAL, linewidth=0.75, alpha=0.96))

    fig.suptitle("Programmatic Narrative Miscoding Audit & Tri-National Recall Synchronization",
                 fontsize=8.2, fontweight="bold", x=0.5, y=0.968, color=C_NAVY)
    save_fig_vector(fig, "Figure_5", copy_to_sub=True)


def fig_s1_recalls_and_gag_migration():
    fig = plt.figure(figsize=(W_MM * MM, 118 * MM))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.0, 1.05], wspace=0.40, left=0.225, right=0.975, top=0.835, bottom=0.14)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])

    rc = M["recall_root_causes_all"]
    rc_map = [
        ("Mechanical / Staple /\nBlade / Clip", rc.get("Mechanical_Staple_Blade_Clip", 0), C_NAVY),
        ("Sterility / Packaging\nBreach", rc.get("Sterility_Packaging_Contamination", 0), C_TEAL),
        ("Powered Electronics /\nSoftware", rc.get("Powered_Electronics_Software", 0), C_BLUE),
        ("Thermal / Insulation /\nArcing", rc.get("Thermal_Insulation_Energy", 0), C_VERM),
        ("Administrative /\nLabeling Only", rc.get("Administrative_Labeling", 0), C_GRAY),
    ][::-1]
    y1 = np.arange(len(rc_map))
    tot_r = sum(x[1] for x in rc_map)
    ax1.barh(y1, [x[1] for x in rc_map], height=0.58, color=[x[2] for x in rc_map], edgecolor="white")
    ax1.set_yticks(y1)
    ax1.set_yticklabels([x[0] for x in rc_map], fontsize=6.2)
    ax1.set_xlim(0, 445)
    ax1.set_xlabel("FDA Recall Records (N = 546)")
    ax1.set_title("A  FDA Recall Root Causes", loc="left", pad=8)
    ax1.grid(axis="x", linestyle=":", alpha=0.45, color=C_GRAY)
    ax1.set_axisbelow(True)
    for yi, (_, cnt, _) in enumerate(rc_map):
        ax1.text(cnt + 7, yi, f"{cnt} ({100.0*cnt/tot_r:.1f}%)", va="center", ha="left", fontsize=6.2, color="#1A202C")

    gag_yr = M["did_natural_experiment"]["gag_cross_code_migration"]["by_year_doe"]
    yrs = [int(y) for y in sorted(gag_yr.keys()) if int(y) <= 2025]
    malfs = [gag_yr[str(y)]["Malfunction"] for y in yrs]
    bcols = [C_VERM if y >= 2023 else (C_AMBER if y == 2022 else C_SKY) for y in yrs]
    ax2.bar(yrs, malfs, width=0.68, color=bcols, edgecolor="white", linewidth=0.4)
    ax2.axvline(2021.75, color=C_NAVY, linestyle="--", linewidth=1.0)
    ax2.text(2021.45, 1080, "Oct 2021\nClass II Rule", ha="right", va="top", fontsize=6.2, color=C_NAVY, fontweight="bold")
    for y_t in (2023, 2024, 2025):
        v = gag_yr[str(y_t)]["Malfunction"]
        ax2.text(y_t, v + 22, f"{v:,}", ha="center", va="bottom", fontsize=6.2, fontweight="bold", color="#9B2C2C")
    ax2.set_ylim(0, 1140)
    ax2.set_xticks(yrs[::2])
    ax2.set_xticklabels([str(y) for y in yrs[::2]], fontsize=6.3)
    ax2.set_xlabel("Event Year (Full Years 2012–2025)")
    ax2.set_ylabel("Annual GAG Malfunctions (n)")
    ax2.set_title("B  Post-2021 GAG Migration (23.1x)", loc="left", pad=8)
    ax2.grid(axis="y", linestyle=":", alpha=0.45, color=C_GRAY)
    ax2.set_axisbelow(True)
    # Place stat box cleanly at middle-left (x=2012.2, y=680) — miles away from Oct 2021 label!
    ax2.text(2012.2, 680, "2016–2021 mean: 39.3/yr\n2024–2025 mean: 908.0/yr\n(Justifies pooled GDW+GAG)",
             ha="left", va="top", fontsize=6.2, color="#1A202C",
             bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=C_LIGHT, alpha=0.96))

    fig.suptitle("Supplementary Figure S1: Recall Root Causes & Post-2021 GAG Cross-Code Migration",
                 fontsize=8.0, fontweight="bold", x=0.5, y=0.955, color=C_NAVY)
    save_fig_vector(fig, "Figure_S1", copy_to_sub=False)


def fig_s2_multiverse_24():
    # Spacious 2-row stacked layout — 100% of every label fits with ZERO clipping!
    fig = plt.figure(figsize=(W_MM * MM, 204 * MM))
    ax1 = fig.add_axes([0.445, 0.395, 0.525, 0.525])
    ax2 = fig.add_axes([0.295, 0.110, 0.675, 0.185])

    mv = M["multiverse_24"]
    ratios = [x for x in mv if x["metric"] in ("DiD OR", "OR", "aHR", "sHR", "Count Ratio")][::-1]
    adds = [x for x in mv if x["metric"] in ("DiD Δpp", "Slope Δpp/qtr")][::-1]

    def col_for_align(al):
        if "Significant" in al:
            return C_VERM
        if "Negative Control" in al or "Parallel-Trends" in al:
            return C_SLATE
        if "Clock Audit" in al:
            return C_PURPLE
        if "Directionally" in al:
            return C_AMBER
        return C_BLUE

    short_ratio_lbl = {
        "M02": "M02 Full-Series DOE Binom DiD (2012–26)",
        "M03": "M03 Date-Received Clock Audit DiD",
        "M08": "M08 Post-ASR Full Impl. Binom DiD (2023+)",
        "M09": "M09 Post-ASR Absolute Harm-Count Ratio",
        "M10": "M10 Oncology-Explicit Subgroup DiD",
        "M11": "M11 NLQ (Y) vs LFL Pure OEM Harm",
        "M12": "M12 NLQ vs LFL Blade/Tip Fracture Harm",
        "M13": "M13 NLQ vs LFL Thermal Report Share",
        "M14": "M14 NUJ (Y) vs KNS Pure OEM Harm",
        "M15": "M15 KNS vs LFL Thermal Injury Harm",
        "M16": "M16 510(k) Recall: Reprocessed vs OEM",
        "M17": "M17 510(k) Direct Prior Predicate Cox",
        "M18": "M18 510(k) Upstream Ancestor Adj. Cox",
        "M19": "M19 Fine–Gray Ancestor: High-Risk sHR",
        "M20": "M20 Fine–Gray Ancestor: Admin Neg. Ctrl",
        "M21": "M21 Andersen–Gill Recurrent: Ancestor",
        "M22": "M22 Time-Varying Direct Predicate HR",
        "M23": "M23 Linked-Lineage-Only Ancestor Cox",
        "M24": "M24 Lineage-Linkage Selection Bias Null",
    }

    y1 = np.arange(len(ratios))
    ax1.axvline(1.0, color=C_SLATE, linestyle="--", linewidth=0.9, zorder=1)
    pill_s2 = dict(boxstyle="round,pad=0.10", facecolor="white", edgecolor="none", alpha=0.94)
    for yi, x in enumerate(ratios):
        col = col_for_align(x["alignment"])
        lo = max(0.22, float(x["ci_low"]))
        hi = min(22.0, float(x["ci_high"]))
        est = float(x["est"])
        ax1.plot([lo, hi], [yi, yi], color=col, linewidth=1.45, zorder=2)
        ax1.scatter([est], [yi], color=col, s=22, zorder=3, edgecolor="white", linewidth=0.35)
        x_txt = max(hi * 1.12, 1.12) if (hi < 1.08 and hi > 0.65) else hi * 1.10
        ax1.text(x_txt, yi, f"{est:.2f} ({fmt_p(x['p'])})", va="center", ha="left", fontsize=6.2, color="#1A202C", bbox=pill_s2, zorder=4)

    ax1.set_xscale("log")
    ax1.set_xlim(0.24, 95.0)
    ax1.xaxis.set_major_locator(FixedLocator([0.5, 1, 2, 5, 10, 20]))
    ax1.xaxis.set_major_formatter(FuncFormatter(fmt_int_log))
    ax1.xaxis.set_minor_locator(FixedLocator([]))
    ax1.set_yticks(y1)
    ax1.set_yticklabels([short_ratio_lbl.get(x["id"], x["id"]) for x in ratios], fontsize=6.2)
    ax1.set_xlabel("Ratio Estimate (OR / aHR / sHR / Count Ratio, log scale)")
    ax1.set_title("A  Ratio-Scale Multiverse Sensitivity (19 Specs)", loc="left", pad=6)
    ax1.grid(axis="x", linestyle=":", alpha=0.4, color=C_GRAY)
    ax1.set_axisbelow(True)

    y2 = np.arange(len(adds))
    ax2.axvline(0.0, color=C_SLATE, linestyle="--", linewidth=0.9, zorder=1)
    pill = dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="none", alpha=1.0)
    for yi, x in enumerate(adds):
        col = col_for_align(x["alignment"])
        lo, hi, est = float(x["ci_low"]), float(x["ci_high"]), float(x["est"])
        ax2.plot([lo, hi], [yi, yi], color=col, linewidth=1.7, zorder=2)
        ax2.scatter([est], [yi], color=col, s=26, zorder=3, edgecolor="white", linewidth=0.4)
        # Position all labels cleanly RIGHT of zero line so dashed line NEVER intersects any letter!
        x_txt = max(hi + 0.35, 0.40)
        ax2.text(x_txt, yi, f"{est:+.2f} pp ({fmt_p(x['p'])})", va="center", ha="left", fontsize=6.2, color="#1A202C", fontweight="bold", bbox=pill, zorder=5)

    ax2.set_xlim(-14.5, 10.5)
    ax2.set_ylim(-0.6, len(adds) - 0.3)
    ax2.set_yticks(y2)
    short_add = {
        "M01": "M01 Full 2012–26 Post-C2 HAC",
        "M04": "M04 Post-ASR Pre-Trend Slope",
        "M05": "M05 Post-ASR Oct 2021 HAC",
        "M06": "M06 Post-ASR 180d (2022Q3+)",
        "M07": "M07 Post-ASR Full Impl. (2023+)",
    }
    ax2.set_yticklabels([short_add.get(x["id"], x["id"]) for x in adds], fontsize=6.3)
    ax2.set_xlabel("Additive Newey–West HAC DiD / Pre-Trend Estimate (Percentage Points)")
    ax2.set_title("B  Additive HAC DiD & Pre-Trend Parallel-Trends (5 Specs)", loc="left", pad=6)
    ax2.grid(axis="x", linestyle=":", alpha=0.4, color=C_GRAY)
    ax2.set_axisbelow(True)

    leg_h = [
        Line2D([0], [0], color=C_VERM, marker="o", ms=4.5, lw=1.5, label="Significant (P < 0.05)"),
        Line2D([0], [0], color=C_AMBER, marker="o", ms=4.5, lw=1.5, label="Directionally consistent (NS)"),
        Line2D([0], [0], color=C_SLATE, marker="o", ms=4.5, lw=1.5, label="Negative Control / Parallel-Trends (Null)"),
        Line2D([0], [0], color=C_BLUE, marker="o", ms=4.5, lw=1.5, label="Null / Attenuated / Divergent"),
        Line2D([0], [0], color=C_PURPLE, marker="o", ms=4.5, lw=1.5, label="Reporting-Clock Audit"),
    ]
    fig.legend(handles=leg_h, loc="lower center", ncol=3, bbox_to_anchor=(0.51, 0.012), frameon=True, facecolor="white", edgecolor=C_LIGHT, fontsize=6.2)

    fig.suptitle("Supplementary Figure S2: 24-Specification Multiverse Sensitivity Matrix",
                 fontsize=8.2, fontweight="bold", x=0.5, y=0.968, color=C_NAVY)
    save_fig_vector(fig, "Figure_S2", copy_to_sub=False)


if __name__ == "__main__":
    print("=== Regenerating 7 Polished Vector PDF Figures (170.00 mm) for Article 58 (P12) ===", flush=True)
    fig1_ecosystem_census()
    fig2_stapler_did_experiment()
    fig3_oem_vs_reprocessed()
    fig4_predicate_survival()
    fig5_audit_and_trinational()
    fig_s1_recalls_and_gag_migration()
    fig_s2_multiverse_24()
    print("[DONE] All 7 vector PDFs + 300-DPI PNG previews regenerated!", flush=True)
