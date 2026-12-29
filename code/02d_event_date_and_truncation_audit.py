#!/usr/bin/env python3
"""Lightweight sensitivity sensitivity & verification audit for Surgical Device Vigilance Audit (Drug Safety).
Computes:
  1. Event-date (DOE) eligibility per code & matched-window arm/period DOE-to-REC ratios + extraction cutoff.
  2. Late-quarter reporting-delay truncation sensitivity (excluding 2026Q3 and 2026Q2-2026Q3) on paired-quarter HAC DiD & IRR.
  3. Annual stapler DOE counts (2012-2025) verifying 2017-2019 vs 2020-2022 ranges and 2019 vs 2022 counts.
  4. Clearance-level unadjusted 510(k) recall counts by energy product code (NLQ, LFL, NUJ, KNS).
  5. 300-case narrative audit sampling frame, Engine B pre-IMDRF fallback frequency, and 6/190 vs 6/192 exact Clopper-Pearson CIs.
  6. Tri-national recall posting-date proxy flags (6/18), direct-posting-only (n=12), and event-level deduplicated (n=16) sensitivities.
"""
from __future__ import annotations
import csv, gzip, json, math
from collections import defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm

CODE_DIR = Path(__file__).resolve().parent
WORK_DIR = CODE_DIR.parent
RAW_DIR = WORK_DIR / "01_raw_data"
RES_DIR = WORK_DIR / "03_results"


def cp_ci(k: int, n: int) -> dict:
    lo = 0.0 if k == 0 else float(stats.beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(stats.beta.ppf(0.975, k + 1, n - k))
    return {"k": k, "n": n, "pct": round(100.0 * k / n, 2), "ci_low_pct": round(100.0 * lo, 2), "ci_high_pct": round(100.0 * hi, 2)}


def main():
    mr = json.loads((RES_DIR / "master_results.json").read_text())
    mc = json.loads((RAW_DIR / "primary/fda_maude_census_and_did_8codes.json").read_text())
    panel = pd.read_csv(RES_DIR / "surgical_did_quarterly_panel.csv")

    # 1. DOE eligibility & extraction cutoff
    per_code_elig = []
    tot_rec = tot_doe = 0
    for c in mr["census_per_code"]:
        rn, dn = int(c["mdr_2003_rec"]), int(c["mdr_2003_doe"])
        tot_rec += rn; tot_doe += dn
        per_code_elig.append({
            "code": c["code"], "post2003_rec": rn, "valid_post2003_doe": dn,
            "excluded_n": rn - dn, "elig_pct": round(100.0 * dn / rn, 2),
            "harm_rec_pct": round(float(c["harm_2003_rec_pct"]), 2),
            "harm_doe_pct": round(float(c["harm_2003_doe_pct"]), 2),
        })
    arm_window_cov = {}
    for arm_lbl, tv in [("staplers_GDW_GAG", 1), ("comparators_LFL_FZP", 0)]:
        arm_window_cov[arm_lbl] = {}
        for wlbl, q0, q1 in [("2012Q1_2026Q3", "2012Q1", "2026Q3"), ("2019Q3_2022Q4", "2019Q3", "2022Q4"), ("2023Q1_2026Q3", "2023Q1", "2026Q3")]:
            d_sub = panel[(panel["spec"] == "primary_doe_stap_vs_lflfzp") & (panel["treat"] == tv) & (panel["quarter"] >= q0) & (panel["quarter"] <= q1)]
            r_sub = panel[(panel["spec"] == "audit_rec_stap_vs_lflfzp") & (panel["treat"] == tv) & (panel["quarter"] >= q0) & (panel["quarter"] <= q1)]
            dt, rt = int(d_sub["total"].sum()), int(r_sub["total"].sum())
            dh, rh = int(d_sub["harm"].sum()), int(r_sub["harm"].sum())
            arm_window_cov[arm_lbl][wlbl] = {
                "doe_total": dt, "doe_harm": dh, "doe_harm_pct": round(100.0 * dh / dt, 2),
                "rec_total": rt, "rec_harm": rh, "rec_harm_pct": round(100.0 * rh / rt, 2),
                "doe_to_rec_ratio_pct": round(100.0 * dt / rt, 1),
            }

    # 2. Late-quarter truncation sensitivity (post-ASR 2019Q3+, cut 2023Q1, paired-quarter HAC lag-4)
    tdf = panel[(panel["spec"] == "primary_doe_stap_vs_lflfzp") & (panel["treat"] == 1) & (panel["quarter"] >= "2019Q3")]
    cdf = panel[(panel["spec"] == "primary_doe_stap_vs_lflfzp") & (panel["treat"] == 0) & (panel["quarter"] >= "2019Q3")]
    mg0 = tdf.merge(cdf, on="quarter", suffixes=("_t", "_c")).sort_values("quarter").reset_index(drop=True)
    trunc_sens = {}
    for lbl, excl in [("full_2019Q3_2026Q3", ()), ("excl_2026Q3", ("2026Q3",)), ("excl_2026Q2_2026Q3", ("2026Q2", "2026Q3"))]:
        mg = mg0[~mg0["quarter"].isin(excl)].copy()
        post = (mg["quarter"] >= "2023Q1").astype(float).values
        X = sm.add_constant(post)
        yd_pct = mg["harm_pct_t"].values - mg["harm_pct_c"].values
        yd_harm = np.log(mg["harm_t"].astype(float).values + 0.5) - np.log(mg["harm_c"].astype(float).values + 0.5)
        m_p = sm.OLS(yd_pct, X).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)
        m_h = sm.OLS(yd_harm, X).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)
        ci_p = m_p.conf_int()[1]; ci_h = np.exp(m_h.conf_int()[1])
        trunc_sens[lbl] = {
            "n_quarters": int(len(mg)), "df": int(len(mg) - 2),
            "share_did_pp": round(float(m_p.params[1]), 2),
            "share_ci_low": round(float(ci_p[0]), 2), "share_ci_high": round(float(ci_p[1]), 2),
            "share_p": float(m_p.pvalues[1]),
            "harm_irr": round(float(math.exp(m_h.params[1])), 3),
            "harm_irr_ci_low": round(float(ci_h[0]), 3), "harm_irr_ci_high": round(float(ci_h[1]), 3),
            "harm_irr_p": float(m_h.pvalues[1]),
        }

    # 3. Annual stapler DOE counts (2012-2025)
    st_doe = panel[(panel["spec"] == "primary_doe_stap_vs_lflfzp") & (panel["treat"] == 1)].copy()
    st_doe["year"] = st_doe["quarter"].str[:4]
    annual_staplers = {}
    for yr, g in st_doe.groupby("year"):
        h, m, t = int(g["harm"].sum()), int(g["Malfunction"].sum()), int(g["total"].sum())
        d, i_ = int(g["Death"].sum()), int(g["Injury"].sum())
        annual_staplers[yr] = {"harm": h, "death": d, "injury": i_, "malfunction": m, "other": t - h - m, "total": t, "harm_pct": round(100.0 * h / t, 2)}

    # 4. 510(k) clearance recall proportions by energy code
    sdf = pd.read_csv(RES_DIR / "surgical_510k_survival.csv")
    energy_510k = {}
    for c in ["LFL", "NLQ", "KNS", "NUJ"]:
        sub = sdf[sdf["product_code"] == c]
        ev = int((sub["event_any"] > 0).sum())
        energy_510k[c] = {"clearances": int(len(sub)), "recalled": ev, "pct": round(100.0 * ev / len(sub), 1)}

    # 5. 300-case Engine B fallback & exact single-case denominators
    with gzip.open(RAW_DIR / "primary/fda_maude_narratives_8codes.json.gz", "rt") as f:
        nar_raw = json.load(f)
    nar_by_id = {str(r["mdr_report_key"]): r for r in nar_raw["results"]}
    adf = pd.read_csv(RES_DIR / "surgical_300case_adjudication.csv")
    fb_all = sum(1 for k in adf["mdr_report_key"] if not [p for p in (nar_by_id[str(k)].get("patient_problems") or []) if str(p).strip()])
    fb_malf = sum(1 for _, r in adf[adf["event_type"] == "Malfunction"].iterrows() if not [p for p in (nar_by_id[str(r["mdr_report_key"])].get("patient_problems") or []) if str(p).strip()])
    audit_300_ext = {
        "sampling_frame_primary_coded_narratives": 9552,
        "date_received_min": str(adf["date_received"].min()),
        "date_received_max": str(adf["date_received"].max()),
        "engine_b_fallback_triggered_all_300": fb_all,
        "engine_b_fallback_triggered_malf_192": fb_malf,
        "consensus_all_192": cp_ci(8, 192),
        "single_case_excl_lit_190": cp_ci(6, 190),
        "single_case_orig_denom_192": cp_ci(6, 192),
    }

    # 6. Tri-national proxy audit, direct-only (n=12), and event-level (n=16)
    with gzip.open(RAW_DIR / "primary/fda_recalls_8codes.json.gz", "rt") as f:
        rec_raw = json.load(f)
    ev_posted = defaultdict(set)
    def collect_rec(obj):
        if isinstance(obj, list):
            for x in obj:
                if isinstance(x, dict) and x.get("res_event_number"):
                    ev_posted[str(x["res_event_number"])].add(x.get("event_date_posted"))
        elif isinstance(obj, dict):
            for v in obj.values(): collect_rec(v)
    collect_rec(rec_raw)

    tdf_tri = pd.read_csv(RES_DIR / "surgical_trinational_pairs.csv")
    pair_flags = []
    direct_lags, proxy_lags = [], []
    by_ev = defaultdict(list)
    for idx, r in tdf_tri.iterrows():
        eid = str(r["fda_event_id"])
        has_direct = any(v for v in ev_posted.get(eid, set()) if v)
        lag = int(r["lag_vs_fda_post_days"])
        (direct_lags if has_direct else proxy_lags).append(lag)
        by_ev[eid].append(lag)
        pair_flags.append({
            "pair_no": idx + 1, "agency": r["agency"], "fda_event_id": eid,
            "fda_code": r["fda_code"], "fda_post_date": r["fda_post_date"],
            "is_enforcement_proxy": not has_direct, "lag_vs_fda_post_days": lag,
        })
    ev_means = [float(np.mean(v)) for v in by_ev.values()]
    ev_earliest = [float(min(v)) for v in by_ev.values()]
    tri_sens = {
        "n_pairs": len(pair_flags), "n_unique_fda_events": len(by_ev),
        "n_direct_posting": len(direct_lags), "n_enforcement_proxy": len(proxy_lags),
        "proxy_pair_numbers": [p["pair_no"] for p in pair_flags if p["is_enforcement_proxy"]],
        "proxy_fda_events": sorted(set(p["fda_event_id"] for p in pair_flags if p["is_enforcement_proxy"])),
        "repeated_fda_events": {k: v for k, v in by_ev.items() if len(v) > 1},
        "direct_posting_only_n12": {
            "n": len(direct_lags), "earlier_n": sum(1 for x in direct_lags if x < 0),
            "median": float(np.median(direct_lags)),
            "iqr": [round(float(np.percentile(direct_lags, 25)), 1), round(float(np.percentile(direct_lags, 75)), 1)],
            "wilcoxon_p": float(stats.wilcoxon(direct_lags).pvalue),
        },
        "event_level_mean_n16": {
            "n": len(ev_means), "earlier_n": sum(1 for x in ev_means if x < 0),
            "median": float(np.median(ev_means)),
            "iqr": [round(float(np.percentile(ev_means, 25)), 1), round(float(np.percentile(ev_means, 75)), 1)],
            "wilcoxon_p": float(stats.wilcoxon(ev_means).pvalue),
        },
        "event_level_earliest_n16": {
            "n": len(ev_earliest), "earlier_n": sum(1 for x in ev_earliest if x < 0),
            "median": float(np.median(ev_earliest)),
            "iqr": [round(float(np.percentile(ev_earliest, 25)), 1), round(float(np.percentile(ev_earliest, 75)), 1)],
            "wilcoxon_p": float(stats.wilcoxon(ev_earliest).pvalue),
        },
        "pair_flags": pair_flags,
    }

    out = {
        "maude_extraction_utc": mc["fetched_at_utc"],
        "doe_eligibility_total": {"post2003_rec": tot_rec, "valid_post2003_doe": tot_doe, "excluded_n": tot_rec - tot_doe, "elig_pct": round(100.0 * tot_doe / tot_rec, 2)},
        "doe_eligibility_per_code": per_code_elig,
        "matched_window_doe_to_rec_coverage": arm_window_cov,
        "late_quarter_truncation_sensitivity_2023Q1": trunc_sens,
        "annual_staplers_doe": annual_staplers,
        "energy_510k_clearances_by_code": energy_510k,
        "audit_300_extended": audit_300_ext,
        "trinational_sensitivity": tri_sens,
    }
    out_path = RES_DIR / "event_date_and_truncation_audit.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} ({out_path.stat().st_size} bytes)")
    print("  Direct-posting n=12:", tri_sens["direct_posting_only_n12"])
    print("  Event-level mean n=16:", tri_sens["event_level_mean_n16"])
    print("  Late-trunc excl 2026Q3:", trunc_sens["excl_2026Q3"])
    print("  Late-trunc excl 2026Q2-Q3:", trunc_sens["excl_2026Q2_2026Q3"])
    print("  Engine B fallback:", audit_300_ext["engine_b_fallback_triggered_all_300"], "/ 300")


if __name__ == "__main__":
    main()
