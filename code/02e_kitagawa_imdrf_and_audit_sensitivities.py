#!/usr/bin/env python3
"""Comprehensive Sensitivity and Validation Suite & Sensitivity Suite for Surgical Device Vigilance Audit.

Computes and seals all supplemental analyses into `_WORK/03_results/kitagawa_imdrf_and_audit_sensitivities.json`:
  1. Kitagawa/Oaxaca decomposition of GDW+GAG harm-share decline (2019Q3-2022Q4 vs 2023Q1-2026Q3) + unweighted quarterly means.
  2. Clean pre-rule baseline (2019Q3-2021Q3) Dynamic Event-Study DiD & 3-period model + 2024 VMSR confounding sensitivities.
  3. Complete 2012-2026Q3 annual GAG counts (explicitly including 2022 and 2023).
  4. Full-census structured IMDRF & strict thermal text energy contrasts (Dec 14, 2026 cutoff) + local 4,250 narrative contamination audit & Event-Description negation-guarded fracture sensitivity.
  5. 300-case known-harm sensitivity matrix (104 Injury, 4 Death), stratified Malfunction-only & Injury/Death-only reliability, volume-weighted census projection, and 192-malfunction literature-review audit.
  6. 510(k) manufacturer cluster counts & Herfindahl-Hirschman Index (HHI) overall and by device family.
  7. Tri-national recall sensitivities (all pairs, direct-posting-only, unique FDA events, excluding RA-76796 page update / UK -120 d boundary, plus US FDA 159-event direct vs proxy split).
"""
from __future__ import annotations

import gzip
import json
import math
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

CODE_DIR = Path(__file__).resolve().parent
WORK_DIR = CODE_DIR.parent
RAW_DIR = WORK_DIR / "01_raw_data"
RES_DIR = WORK_DIR / "03_results"


def exact_2x2(a: int, tot1: int, c: int, tot2: int) -> dict:
    b = tot1 - a
    d = tot2 - c
    or_f, fp = stats.fisher_exact([[a, b], [c, d]])
    y_mat = np.array([[a, b], [c, d]], dtype=float)
    X = sm.add_constant(np.array([1.0, 0.0]))
    try:
        gm = sm.GLM(y_mat, X, family=sm.families.Binomial()).fit()
        lor = float(gm.params[1])
        se = float(gm.bse[1])
        logit_or = float(math.exp(lor))
        lo = float(math.exp(lor - 1.96 * se))
        hi = float(math.exp(lor + 1.96 * se))
    except Exception:
        logit_or = float(or_f)
        se = math.sqrt(1 / max(a, 0.5) + 1 / max(b, 0.5) + 1 / max(c, 0.5) + 1 / max(d, 0.5))
        lo = float(math.exp(math.log(max(logit_or, 1e-12)) - 1.96 * se))
        hi = float(math.exp(math.log(max(logit_or, 1e-12)) + 1.96 * se))
    return {
        "a": int(a), "n1": int(tot1), "rate1_pct": round(100.0 * a / max(1, tot1), 2),
        "c": int(c), "n2": int(tot2), "rate2_pct": round(100.0 * c / max(1, tot2), 2),
        "logit_or": round(logit_or, 3), "ci_low": round(lo, 3), "ci_high": round(hi, 3),
        "fisher_p": float(fp),
    }


def kap_ac1(a, b) -> dict:
    lvls = sorted(set(map(str, a)) | set(map(str, b)))
    idx = {v: i for i, v in enumerate(lvls)}
    k = len(lvls)
    mat = np.zeros((k, k), dtype=float)
    for x, y in zip(a, b):
        mat[idx[str(x)], idx[str(y)]] += 1
    n = mat.sum()
    po = np.trace(mat) / n
    pe = (mat.sum(axis=1) * mat.sum(axis=0)).sum() / (n ** 2)
    kap = 1.0 if abs(1 - pe) < 1e-12 else (po - pe) / (1 - pe)
    se = math.sqrt(max(1e-12, po * (1 - po) / (n * (1 - pe) ** 2)))
    pi_k = (mat.sum(axis=1) + mat.sum(axis=0)) / (2.0 * n)
    pe_ac1 = float((pi_k * (1.0 - pi_k)).sum() / (k - 1)) if k > 1 else 0.0
    ac1 = 1.0 if abs(1 - pe_ac1) < 1e-12 else (po - pe_ac1) / (1 - pe_ac1)
    return {
        "n": int(n), "po_pct": round(100.0 * po, 1),
        "kappa": round(float(kap), 3),
        "ci_low": round(max(-1.0, float(kap - 1.96 * se)), 3),
        "ci_high": round(min(1.0, float(kap + 1.96 * se)), 3),
        "ac1": round(float(ac1), 3),
    }


def summarize_lags(vals) -> dict:
    arr = np.array(vals, dtype=float)
    if len(arr) == 0:
        return {"n": 0}
    _, wp = stats.wilcoxon(arr, zero_method="wilcox", correction=True, method="approx")
    return {
        "n": int(len(arr)),
        "earlier_n": int(np.sum(arr < 0)),
        "pct_earlier": round(float(100.0 * np.mean(arr < 0)), 1),
        "median": round(float(np.median(arr)), 1),
        "iqr_low": round(float(np.percentile(arr, 25)), 1),
        "iqr_high": round(float(np.percentile(arr, 75)), 1),
        "min": int(np.min(arr)),
        "max": int(np.max(arr)),
        "wilcoxon_p": float(wp),
    }


def main():
    panel = pd.read_csv(RES_DIR / "surgical_did_quarterly_panel.csv")
    mc = json.loads((RAW_DIR / "primary/fda_maude_census_and_did_8codes.json").read_text())
    imdrf_raw = json.loads((RAW_DIR / "primary/fda_imdrf_and_strict_energy.json").read_text())
    adf = pd.read_csv(RES_DIR / "surgical_300case_adjudication.csv")
    sdf = pd.read_csv(RES_DIR / "surgical_510k_survival.csv")
    tri_df = pd.read_csv(RES_DIR / "surgical_trinational_pairs.csv")

    # 1. Kitagawa / Oaxaca Decomposition + Unweighted Quarterly Means
    gdw = panel[(panel["spec"] == "sens_doe_gdw_only") & (panel["treat"] == 1)]
    gag = panel[(panel["spec"] == "sens_doe_gag_only") & (panel["treat"] == 1)]
    stap = panel[(panel["spec"] == "primary_doe_stap_vs_lflfzp") & (panel["treat"] == 1)]
    ctrl = panel[(panel["spec"] == "primary_doe_stap_vs_lflfzp") & (panel["treat"] == 0)]

    def agg_w(df_a, lo, hi):
        w = df_a[(df_a["quarter"] >= lo) & (df_a["quarter"] <= hi)]
        return {
            "n_qtr": int(len(w)),
            "harm": int(w["harm"].sum()),
            "malf": int(w["Malfunction"].sum()),
            "total": int(w["total"].sum()),
            "other": int(w["total"].sum() - w["harm"].sum() - w["Malfunction"].sum()),
            "harm_per_q": round(float(w["harm"].sum() / len(w)), 2),
            "malf_per_q": round(float(w["Malfunction"].sum() / len(w)), 2),
            "pooled_pct": round(100.0 * float(w["harm"].sum()) / max(1, float(w["total"].sum())), 2),
            "unweighted_mean_pct": round(float(w["harm_pct"].mean()), 2),
        }

    g0, g1 = agg_w(gdw, "2019Q3", "2022Q4"), agg_w(gdw, "2023Q1", "2026Q3")
    a0, a1 = agg_w(gag, "2019Q3", "2022Q4"), agg_w(gag, "2023Q1", "2026Q3")
    s0, s1 = agg_w(stap, "2019Q3", "2022Q4"), agg_w(stap, "2023Q1", "2026Q3")
    c0, c1 = agg_w(ctrl, "2019Q3", "2022Q4"), agg_w(ctrl, "2023Q1", "2026Q3")

    N0, N1 = g0["total"] + a0["total"], g1["total"] + a1["total"]
    wg0, wa0 = g0["total"] / N0, a0["total"] / N0
    wg1, wa1 = g1["total"] / N1, a1["total"] / N1
    pg0, pa0 = 100.0 * g0["harm"] / g0["total"], 100.0 * a0["harm"] / a0["total"]
    pg1, pa1 = 100.0 * g1["harm"] / g1["total"], 100.0 * a1["harm"] / a1["total"]
    kitagawa = {
        "gdw_pre": g0, "gdw_post": g1,
        "gag_pre": a0, "gag_post": a1,
        "pooled_stapler_pre": s0, "pooled_stapler_post": s1,
        "comparator_pre": c0, "comparator_post": c1,
        "gdw_delta_harm_per_q": round(g1["harm_per_q"] - g0["harm_per_q"], 2),
        "gag_delta_harm_per_q": round(a1["harm_per_q"] - a0["harm_per_q"], 2),
        "gag_offset_pct_of_gdw_drop": round(100.0 * (a1["harm_per_q"] - a0["harm_per_q"]) / abs(g1["harm_per_q"] - g0["harm_per_q"]), 1),
        "gdw_weight_pre_pct": round(100.0 * wg0, 2), "gdw_weight_post_pct": round(100.0 * wg1, 2),
        "gag_weight_pre_pct": round(100.0 * wa0, 2), "gag_weight_post_pct": round(100.0 * wa1, 2),
        "total_change_pp": round((wg1 * pg1 + wa1 * pa1) - (wg0 * pg0 + wa0 * pa0), 2),
        "kitagawa_rate_effect_pp": round(0.5 * (wg0 + wg1) * (pg1 - pg0) + 0.5 * (wa0 + wa1) * (pa1 - pa0), 2),
        "kitagawa_rate_gdw_pp": round(0.5 * (wg0 + wg1) * (pg1 - pg0), 2),
        "kitagawa_rate_gag_pp": round(0.5 * (wa0 + wa1) * (pa1 - pa0), 2),
        "kitagawa_composition_effect_pp": round(0.5 * (pg0 + pg1) * (wg1 - wg0) + 0.5 * (pa0 + pa1) * (wa1 - wa0), 2),
        "oaxaca_prebase_rate_pp": round(wg0 * (pg1 - pg0) + wa0 * (pa1 - pa0), 2),
        "oaxaca_prebase_composition_pp": round(pg0 * (wg1 - wg0) + pa0 * (wa1 - wa0), 2),
        "oaxaca_prebase_interaction_pp": round((wg1 - wg0) * (pg1 - pg0) + (wa1 - wa0) * (pa1 - pa0), 2),
    }

    # 2. Clean Pre-Rule Baseline (2019Q3-2021Q3) Dynamic Event-Study + 3-Period + 2024 VMSR Sensitivities
    t_post = stap[stap["quarter"] >= "2019Q3"].copy()
    c_post = ctrl[ctrl["quarter"] >= "2019Q3"].copy()
    mg = t_post.merge(c_post, on="quarter", suffixes=("_t", "_c")).sort_values("quarter").reset_index(drop=True)
    mg["diff_pct"] = mg["harm_pct_t"] - mg["harm_pct_c"]
    mg["diff_log_harm"] = np.log(mg["harm_t"].astype(float) + 0.5) - np.log(mg["harm_c"].astype(float) + 0.5)

    def phase_bin(q):
        if q <= "2021Q3": return "0_ref_2019Q3_2021Q3"
        if q <= "2022Q2": return "1_trans_2021Q4_2022Q2"
        if q <= "2022Q4": return "2_post180d_2022Q3_2022Q4"
        if q <= "2023Q4": return "3_post2023"
        if q <= "2024Q4": return "4_post2024"
        return "5_post2025_2026Q3"

    mg["phase"] = mg["quarter"].apply(phase_bin)
    X_es = sm.add_constant(pd.get_dummies(mg["phase"], drop_first=True, dtype=float))
    fit_es_p = sm.OLS(mg["diff_pct"], X_es).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)
    fit_es_h = sm.OLS(mg["diff_log_harm"], X_es).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)
    event_study = {}
    for col in X_es.columns:
        if col == "const":
            event_study["ref_baseline_diff_pp"] = round(float(fit_es_p.params[col]), 2)
        else:
            cip = fit_es_p.conf_int().loc[col].tolist()
            cih = np.exp(fit_es_h.conf_int().loc[col].tolist())
            event_study[col] = {
                "share_pp": round(float(fit_es_p.params[col]), 2),
                "share_ci_low": round(float(cip[0]), 2), "share_ci_high": round(float(cip[1]), 2),
                "share_p": float(fit_es_p.pvalues[col]),
                "harm_ratio": round(float(math.exp(fit_es_h.params[col])), 3),
                "harm_ci_low": round(float(cih[0]), 3), "harm_ci_high": round(float(cih[1]), 3),
                "harm_p": float(fit_es_h.pvalues[col]),
            }

    mg["d_214_224"] = ((mg["quarter"] >= "2021Q4") & (mg["quarter"] <= "2022Q4")).astype(float)
    mg["d_231_263"] = (mg["quarter"] >= "2023Q1").astype(float)
    X_3p = sm.add_constant(mg[["d_214_224", "d_231_263"]])
    f3p = sm.OLS(mg["diff_pct"], X_3p).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)
    f3h = sm.OLS(mg["diff_log_harm"], X_3p).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)
    clean_3period = {}
    for col in ("d_214_224", "d_231_263"):
        cip = f3p.conf_int().loc[col].tolist()
        cih = np.exp(f3h.conf_int().loc[col].tolist())
        clean_3period[col] = {
            "share_pp": round(float(f3p.params[col]), 2), "share_ci_low": round(float(cip[0]), 2),
            "share_ci_high": round(float(cip[1]), 2), "share_p": float(f3p.pvalues[col]),
            "harm_ratio": round(float(math.exp(f3h.params[col])), 3), "harm_ci_low": round(float(cih[0]), 3),
            "harm_ci_high": round(float(cih[1]), 3), "harm_p": float(f3h.pvalues[col]),
        }

    vmsr_sens = {}
    for lbl, sub_mg in [
        ("excl_2024Q3_2026Q3_pre_VMSR_rule", mg[mg["quarter"] <= "2024Q2"]),
        ("excl_2024_2025", mg[~mg["quarter"].str[:4].isin(["2024", "2025"])]),
        ("excl_2024_2026_only_2023", mg[mg["quarter"] <= "2023Q4"]),
        ("clean_ref_2019Q3_2021Q3_vs_2023Q1_2024Q2", mg[(mg["quarter"] <= "2021Q3") | ((mg["quarter"] >= "2023Q1") & (mg["quarter"] <= "2024Q2"))]),
    ]:
        post = (sub_mg["quarter"] >= "2023Q1").astype(float).values
        Xv = sm.add_constant(post)
        mp = sm.OLS(sub_mg["diff_pct"].values, Xv).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)
        mh = sm.OLS(sub_mg["diff_log_harm"].values, Xv).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)
        cip = mp.conf_int()[1]; cih = np.exp(mh.conf_int()[1])
        vmsr_sens[lbl] = {
            "n_qtr": int(len(sub_mg)),
            "share_pp": round(float(mp.params[1]), 2), "share_ci_low": round(float(cip[0]), 2),
            "share_ci_high": round(float(cip[1]), 2), "share_p": float(mp.pvalues[1]),
            "harm_ratio": round(float(math.exp(mh.params[1])), 3), "harm_ci_low": round(float(cih[0]), 3),
            "harm_ci_high": round(float(cih[1]), 3), "harm_p": float(mh.pvalues[1]),
        }

    # 3. Full GAG Annual Table (2012-2026Q3)
    gag_annual = {}
    for row in mc["quarterly_did"]["date_of_event"]["GAG_ONLY"]:
        yr = row["quarter"][:4]
        d = gag_annual.setdefault(yr, {"total": 0, "harm": 0, "death": 0, "injury": 0, "malfunction": 0, "other": 0})
        d["total"] += row["total"]; d["harm"] += row["harm"]; d["death"] += row["Death"]
        d["injury"] += row["Injury"]; d["malfunction"] += row["Malfunction"]; d["other"] += row["Other"]
    for yr, d in gag_annual.items():
        d["harm_pct"] = round(100.0 * d["harm"] / max(1, d["total"]), 2)

    # 4. Energy Full-Census Strict Thermal & IMDRF Contrasts + Local 4,250 Contamination Audit
    st = imdrf_raw["strata"]
    energy_imdrf_contrasts = {
        "nlqY_vs_lflNotY_strict_thermal_share": exact_2x2(st["NLQ_Y"]["strict_th_txt"]["total"], st["NLQ_Y"]["base"]["total"], st["LFL_notY"]["strict_th_txt"]["total"], st["LFL_notY"]["base"]["total"]),
        "nlqY_vs_lflNotY_strict_thermal_harm": exact_2x2(st["NLQ_Y"]["strict_th_txt"]["harm"], st["NLQ_Y"]["strict_th_txt"]["total"], st["LFL_notY"]["strict_th_txt"]["harm"], st["LFL_notY"]["strict_th_txt"]["total"]),
        "nlqY_vs_lflNotY_imdrf_thermal_any_share": exact_2x2(st["NLQ_Y"]["imdrf_th_any"]["total"], st["NLQ_Y"]["base"]["total"], st["LFL_notY"]["imdrf_th_any"]["total"], st["LFL_notY"]["base"]["total"]),
        "nlqY_vs_lflNotY_imdrf_patient_burn_share": exact_2x2(st["NLQ_Y"]["imdrf_th_pp"]["total"], st["NLQ_Y"]["base"]["total"], st["LFL_notY"]["imdrf_th_pp"]["total"], st["LFL_notY"]["base"]["total"]),
        "nlqY_vs_lflNotY_imdrf_break_detach_harm": exact_2x2(st["NLQ_Y"]["imdrf_frac"]["harm"], st["NLQ_Y"]["imdrf_frac"]["total"], st["LFL_notY"]["imdrf_frac"]["harm"], st["LFL_notY"]["imdrf_frac"]["total"]),
        "nujY_vs_knsNotY_strict_thermal_share": exact_2x2(st["NUJ_Y"]["strict_th_txt"]["total"], st["NUJ_Y"]["base"]["total"], st["KNS_notY"]["strict_th_txt"]["total"], st["KNS_notY"]["base"]["total"]),
        "nujY_vs_knsNotY_strict_thermal_harm": exact_2x2(st["NUJ_Y"]["strict_th_txt"]["harm"], st["NUJ_Y"]["strict_th_txt"]["total"], st["KNS_notY"]["strict_th_txt"]["harm"], st["KNS_notY"]["strict_th_txt"]["total"]),
        "nujY_vs_knsNotY_imdrf_break_detach_harm": exact_2x2(st["NUJ_Y"]["imdrf_frac"]["harm"], st["NUJ_Y"]["imdrf_frac"]["total"], st["KNS_notY"]["imdrf_frac"]["harm"], st["KNS_notY"]["imdrf_frac"]["total"]),
        "knsNotY_vs_lflNotY_strict_thermal_harm": exact_2x2(st["KNS_notY"]["strict_th_txt"]["harm"], st["KNS_notY"]["strict_th_txt"]["total"], st["LFL_notY"]["strict_th_txt"]["harm"], st["LFL_notY"]["strict_th_txt"]["total"]),
    }

    with gzip.open(RAW_DIR / "primary/fda_maude_narratives_8codes.json.gz", "rt") as f:
        narr_all = json.load(f)["results"]
    BROAD_TH = re.compile(r"\b(?:thermal|burn|burned|charring|charred|coagul\w*|bowel injury|bowel perforation|perforation|visceral injury|organ injury|arcing|stray energy|overheat\w*|hot tip|necrosis)\b", re.I)
    STRICT_TH = re.compile(r"\b(?:thermal|burn|burned|burns|burning|charr\w*|arcing|stray\s+energy|overheat\w*|hot\s+tip|insulation\s+(?:breach|defect|fail\w*|melt\w*|damage|burn)|spark\w*|scorch\w*)\b", re.I)
    BROAD_FR = re.compile(r"\b(?:fractur\w*|blade broke|tip broke|broken blade|broken tip|jaw broke|detach\w*|fell into|retained|foreign body|fragment|broke off|snapped)\b", re.I)
    NEG_FR = re.compile(r"\b(?:no\s+(?:blade|tip|jaw|piece|part|fragment|component|device)?\s*(?:break\w*|fractur\w*|detach\w*|damage|crack|missing|fragment|fell)|without\s+(?:any\s+)?(?:break\w*|fractur\w*|detach\w*|fragment)|not\s+(?:broken|fractured|detached|damaged|cracked)|no\s+fragments?|no\s+pieces?\s+(?:fell|left|retained|missing))\b", re.I)

    def ev_desc_only(mdr_txt: str) -> str:
        segs = [s.strip() for s in (mdr_txt or "").split(" || ") if s.strip()]
        ev = [re.sub(r"^Description of Event or Problem:\s*", "", s, flags=re.I) for s in segs if re.match(r"^Description of Event", s, re.I)]
        return " ".join(ev) if ev else (mdr_txt or "")

    local_energy_audit = {}
    for c in ["LFL", "NLQ", "KNS", "NUJ"]:
        sub = [r for r in narr_all if r.get("product_code") == c]
        if c in ("LFL", "KNS"):
            sub = [r for r in sub if r.get("reprocessed_and_reused_flag", "").upper() != "Y"]
        b_th = [r for r in sub if BROAD_TH.search(r.get("mdr_text", ""))]
        b_th_nostrict = [r for r in b_th if not STRICT_TH.search(r.get("mdr_text", ""))]
        s_th_ev = [r for r in sub if STRICT_TH.search(ev_desc_only(r.get("mdr_text", "")))]
        b_fr = [r for r in sub if BROAD_FR.search(r.get("mdr_text", ""))]
        ev_fr = [r for r in sub if BROAD_FR.search(NEG_FR.sub(" [NEG] ", ev_desc_only(r.get("mdr_text", ""))))]
        local_energy_audit[c] = {
            "n_local": len(sub),
            "broad_thermal_n": len(b_th),
            "broad_thermal_lacking_strict_n": len(b_th_nostrict),
            "broad_thermal_lacking_strict_pct": round(100.0 * len(b_th_nostrict) / max(1, len(b_th)), 1),
            "strict_thermal_evdesc_n": len(s_th_ev),
            "strict_thermal_evdesc_harm_n": sum(1 for r in s_th_ev if r["event_type"] in ("Death", "Injury")),
            "broad_frac_n": len(b_fr),
            "broad_frac_harm_pct": round(100.0 * sum(1 for r in b_fr if r["event_type"] in ("Death", "Injury")) / max(1, len(b_fr)), 1),
            "evdesc_negguarded_frac_n": len(ev_fr),
            "evdesc_negguarded_frac_harm_n": sum(1 for r in ev_fr if r["event_type"] in ("Death", "Injury")),
            "evdesc_negguarded_frac_harm_pct": round(100.0 * sum(1 for r in ev_fr if r["event_type"] in ("Death", "Injury")) / max(1, len(ev_fr)), 1),
        }

    # 5. 300-Case Sensitivity Matrix, Stratified Reliability, Volume-Weighted Projection
    known_sens = {}
    for et in ("Death", "Injury", "Malfunction"):
        sub = adf[adf["event_type"] == et]
        n = len(sub)
        a1, b1, c1 = int(sub["engA_harm"].sum()), int(sub["engB_harm"].sum()), int(sub["consensus_harm"].sum())
        known_sens[et] = {
            "n": n, "engA_n": a1, "engA_pct": round(100.0 * a1 / n, 1),
            "engB_n": b1, "engB_pct": round(100.0 * b1 / n, 1),
            "consensus_n": c1, "consensus_pct": round(100.0 * c1 / n, 1),
        }
    malf_df = adf[adf["event_type"] == "Malfunction"]
    harm_df = adf[adf["event_type"].isin(["Injury", "Death"])]
    strat_rel = {
        "all_300_harm": kap_ac1(adf["engA_harm"], adf["engB_harm"]),
        "all_300_mech": kap_ac1(adf["engA_mech"], adf["engB_mech"]),
        "malf_192_harm": kap_ac1(malf_df["engA_harm"], malf_df["engB_harm"]),
        "harm_108_harm": kap_ac1(harm_df["engA_harm"], harm_df["engB_harm"]),
    }

    malf_w = {c: mc["per_code"][c]["post2003_received"]["Malfunction"] for c in ["GDW", "GAG", "LFL", "NLQ", "NUJ", "KNS", "FZP", "OCW"]}
    tot_w = {c: mc["per_code"][c]["post2003_received"]["total"] for c in malf_w}
    cons_all = {c: int(malf_df[malf_df["product_code"] == c]["consensus_harm"].sum()) for c in malf_w}
    cons_sgl = dict(cons_all); cons_sgl["OCW"] -= 2

    def wt_proj(wdict, cdict):
        W = sum(wdict.values())
        p = sum((wdict[c] / W) * (cdict[c] / 24.0) for c in wdict)
        v = sum(((wdict[c] / W) ** 2) * (cdict[c] / 24.0) * (1.0 - cdict[c] / 24.0) / 24.0 for c in wdict)
        se = math.sqrt(v)
        return {"pct": round(100.0 * p, 2), "se_pct": round(100.0 * se, 2), "ci_low_pct": round(max(0.0, 100.0 * (p - 1.96 * se)), 2), "ci_high_pct": round(min(100.0, 100.0 * (p + 1.96 * se)), 2)}

    vol_weighted = {
        "by_post2003_malfunction_volume_all": wt_proj(malf_w, cons_all),
        "by_post2003_malfunction_volume_single_case": wt_proj(malf_w, cons_sgl),
        "by_post2003_total_mdr_volume_all": wt_proj(tot_w, cons_all),
        "by_post2003_total_mdr_volume_single_case": wt_proj(tot_w, cons_sgl),
        "dominant_3_codes_share_mdr_pct": round(100.0 * sum(tot_w[c] for c in ("GDW", "LFL", "FZP")) / sum(tot_w.values()), 1),
        "dominant_3_codes_share_malf_pct": round(100.0 * sum(malf_w[c] for c in ("GDW", "LFL", "FZP")) / sum(malf_w.values()), 1),
        "dominant_3_codes_yield": "1/72 (1.4%)",
        "literature_review_sweep_192_confirmed_lit_n": 2,
        "literature_review_mdr_keys": ["15320428", "12497764"],
    }

    # 6. 510(k) Manufacturer Clusters & HHI
    hhi_510k = {}
    for lbl, sub in [("all_8codes", sdf), ("staplers_GDW_GAG", sdf[sdf["product_code"].isin(["GDW", "GAG"])]), ("energy_4codes", sdf[sdf["product_code"].isin(["LFL", "NLQ", "KNS", "NUJ"])])]:
        vc = sub["mfr_norm"].value_counts()
        hhi_510k[lbl] = {
            "n_clearances": int(len(sub)), "n_mfr_clusters": int(len(vc)),
            "hhi": round(float(((vc / len(sub)) ** 2).sum() * 10000), 1),
            "top2_share_pct": round(float(vc.head(2).sum() / len(sub) * 100), 1),
            "top3": vc.head(3).to_dict(),
        }

    # 7. Tri-National Recall Complete Sensitivities & US FDA 159-Event Direct vs Proxy
    by_ev = defaultdict(list)
    by_ev_dir = defaultdict(list)
    for _, r in tri_df.iterrows():
        eid = str(r["fda_event_id"])
        by_ev[eid].append(int(r["lag_vs_fda_post_days"]))
        if not bool(r["is_enforcement_proxy"]):
            by_ev_dir[eid].append(int(r["lag_vs_fda_post_days"]))

    # US FDA 159-event direct vs proxy split
    with gzip.open(RAW_DIR / "primary/fda_recalls_8codes.json.gz", "rt") as f:
        fda_rec = json.load(f)["results"]
    with gzip.open(RAW_DIR / "primary/fda_enforcement_8codes.json.gz", "rt") as f:
        fda_enf = json.load(f)["results"]
    enf_by_ev = {str(e.get("event_id")): e for e in fda_enf if e.get("event_id")}

    def pdate(s):
        if not s: return None
        s = str(s).strip()
        if len(s) == 8 and s.isdigit(): return date(int(s[:4]), int(s[4:6]), int(s[6:8]))
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None

    seen_ev = {}
    for r in fda_rec:
        ev = str(r.get("res_event_number") or "")
        if not ev: continue
        ei = enf_by_ev.get(ev, {})
        di = pdate(r.get("event_date_initiated")) or pdate(ei.get("recall_initiation_date"))
        dp_dir = pdate(r.get("event_date_posted"))
        dp = dp_dir or pdate(ei.get("report_date"))
        if di and dp:
            if ev not in seen_ev or (dp_dir is not None and seen_ev[ev][1]):
                seen_ev[ev] = ((dp - di).days, dp_dir is None)
    fda_all_lags = [v[0] for v in seen_ev.values()]
    fda_dir_lags = [v[0] for v in seen_ev.values() if not v[1]]
    fda_prx_lags = [v[0] for v in seen_ev.values() if v[1]]

    tri_sens = {
        "us_fda_internal_all_159": summarize_lags(fda_all_lags),
        "us_fda_internal_direct_116": summarize_lags(fda_dir_lags),
        "us_fda_internal_proxy_43": summarize_lags(fda_prx_lags),
        "n_pairs_total": int(len(tri_df)),
        "n_unique_fda_events": int(len(by_ev)),
        "n_pairs_hc": int((tri_df["agency"] == "Health_Canada").sum()),
        "n_pairs_uk": int((tri_df["agency"] == "UK_MHRA").sum()),
        "n_direct_pairs": int((~tri_df["is_enforcement_proxy"]).sum()),
        "n_proxy_pairs": int(tri_df["is_enforcement_proxy"].sum()),
        "n_reprocessor_pairs": int(tri_df["is_reproc"].sum()),
        "all_pairs_vs_post": summarize_lags(tri_df["lag_vs_fda_post_days"]),
        "hc_pairs_vs_post": summarize_lags(tri_df[tri_df["agency"] == "Health_Canada"]["lag_vs_fda_post_days"]),
        "uk_pairs_vs_post": summarize_lags(tri_df[tri_df["agency"] == "UK_MHRA"]["lag_vs_fda_post_days"]),
        "direct_posting_only_pairs": summarize_lags(tri_df[~tri_df["is_enforcement_proxy"]]["lag_vs_fda_post_days"]),
        "unique_events_mean": summarize_lags([float(np.mean(v)) for v in by_ev.values()]),
        "unique_events_earliest": summarize_lags([float(min(v)) for v in by_ev.values()]),
        "unique_direct_events_mean": summarize_lags([float(np.mean(v)) for v in by_ev_dir.values()]),
        "excl_ra76796_and_uk_boundary": summarize_lags(tri_df[~tri_df["intl_id"].isin(["RA-76796", "MHRA-cf8f7ea7fa"])]["lag_vs_fda_post_days"]),
        "all_pairs_vs_init": summarize_lags(tri_df["lag_vs_fda_init_days"]),
    }

    # 8. Exact 8-code oncology sum
    fs = mc["forensic_strata"]
    onco_keys = ["STAP_oncology_explicit", "LFL_oem_onco", "NLQ_reproc_onco", "NUJ_reproc_onco", "KNS_oem_onco", "FZP_onco", "OCW_onco"]
    onco_8code_total = {
        "harm": sum(fs[k]["harm"] for k in onco_keys),
        "total": sum(fs[k]["total"] for k in onco_keys),
        "pct": round(100.0 * sum(fs[k]["harm"] for k in onco_keys) / sum(fs[k]["total"] for k in onco_keys), 2),
    }

    out = {
        "kitagawa_oaxaca_decomposition": kitagawa,
        "clean_baseline_event_study": event_study,
        "clean_baseline_3period": clean_3period,
        "vmsr_2024_confounding_sensitivities": vmsr_sens,
        "gag_annual_doe_2012_2026Q3": gag_annual,
        "energy_imdrf_and_strict_thermal_contrasts": energy_imdrf_contrasts,
        "local_4250_energy_narrative_audit": local_energy_audit,
        "audit_300_known_harm_sensitivity": known_sens,
        "audit_300_stratified_reliability": strat_rel,
        "audit_300_volume_weighted_projection": vol_weighted,
        "k510_manufacturer_clusters_hhi": hhi_510k,
        "trinational_sensitivities": tri_sens,
        "oncology_8code_total": onco_8code_total,
    }
    out_p = RES_DIR / "kitagawa_imdrf_and_audit_sensitivities.json"
    out_p.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] Wrote {out_p} ({out_p.stat().st_size:,} bytes)")
    print("  Kitagawa:", kitagawa["kitagawa_rate_effect_pp"], "rate,", kitagawa["kitagawa_composition_effect_pp"], "comp | GAG offset:", kitagawa["gag_offset_pct_of_gdw_drop"], "%")
    print("  Clean 3-period 2023Q1+ vs 2019Q3-2021Q3:", clean_3period["d_231_263"])
    print("  Tri-national final:", tri_sens["n_pairs_total"], "pairs /", tri_sens["n_unique_fda_events"], "events | med:", tri_sens["all_pairs_vs_post"]["median"], "d | direct-only n=", tri_sens["n_direct_pairs"], "med:", tri_sens["direct_posting_only_pairs"]["median"], "d")
    print("  300-case stratified rel:", strat_rel)
    print("  Volume-weighted:", vol_weighted["by_post2003_malfunction_volume_all"], vol_weighted["by_post2003_malfunction_volume_single_case"])


if __name__ == "__main__":
    main()
