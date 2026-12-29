#!/usr/bin/env python3
"""matched-window Surgical Patch Verification & Matched Common-Window Audit for Surgical Device Vigilance Audit (G1-10 / G3-13).
1. Reproduces exact stratified log-rank permutation test with TWO-SIDED P = (1 + sum(|Z_perm| >= |Z_obs|)) / (B + 1)
   using the exact same strata and seed as 02_analyze_surgical_devices.py:934-981.
2. Runs matched common-window decomposition (2019Q3-2022Q4 vs 2023Q1-2026Q3 and 2019Q3-2021Q3 vs 2021Q4-2026Q3)
   comparing absolute quarterly harm counts, absolute quarterly malfunction counts, deaths, and conditional harm share
   across pooled staplers (GDW+GAG), GDW only, GAG only, and concurrent controls (LFL+FZP), with Newey-West HAC
   log-count DiD IRRs and reporting-mix diagnostics.
3. Runs matched common-window (2019Q3-2026Q3 post-ASR) oncology-explicit vs benign/non-oncology narrative contrast.
4. Patches 'robotic robotic' -> 'robotic' in local bibliography files (Ref 9).
"""
from __future__ import annotations
import gzip, json, math, os, re
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import fisher_exact

CODE_DIR = Path(__file__).resolve().parent
WORK_DIR = CODE_DIR.parent
RES_DIR = WORK_DIR / "03_results"
RAW_DIR = WORK_DIR / "01_raw_data/primary"


def run_two_sided_permutation():
    sdf = pd.read_csv(RES_DIR / "surgical_510k_survival.csv").reset_index(drop=True)
    rng = np.random.default_rng(2026058)
    sdf["era_bin"] = pd.cut(sdf["dec_year"], bins=[2002, 2009, 2016, 2027], labels=["e1", "e2", "e3"]).astype(str)
    sdf["perm_stratum"] = sdf["product_code"] + "_" + sdf["era_bin"]

    def run_perm(exp_col: str, n_perm: int = 1000) -> dict:
        def strat_lr_stat(x_vec):
            num = 0.0
            den = 0.0
            for _, g in sdf.groupby("perm_stratum"):
                idx = g.index.values
                t = g["time_years"].values
                e = g["event_any"].values
                x = x_vec[idx]
                if e.sum() == 0 or x.sum() == 0 or x.sum() == len(x):
                    continue
                order = np.argsort(t)
                t_s, e_s, x_s = t[order], e[order], x[order]
                ev_idx = np.where(e_s == 1)[0]
                for ei in ev_idx:
                    rs = (t_s >= t_s[ei])
                    n_r = rs.sum()
                    if n_r <= 1:
                        continue
                    p_r = x_s[rs].sum() / n_r
                    num += (x_s[ei] - p_r)
                    den += p_r * (1.0 - p_r)
            return num / math.sqrt(max(den, 1e-12))

        obs_z = strat_lr_stat(sdf[exp_col].values.copy())
        strata_indices = [g.index.values for _, g in sdf.groupby("perm_stratum")]
        base_x = sdf[exp_col].values.copy()
        null_zs = []
        for _ in range(n_perm):
            px = base_x.copy()
            for idxs in strata_indices:
                px[idxs] = rng.permutation(px[idxs])
            null_zs.append(strat_lr_stat(px))
        null_zs = np.array(null_zs)
        p_two = float((np.sum(np.abs(null_zs) >= abs(obs_z)) + 1) / (n_perm + 1))
        return {
            "obs_z": float(obs_z),
            "null_mean_z": float(null_zs.mean()),
            "null_sd_z": float(null_zs.std()),
            "p_perm_two_sided": p_two,
            "n_perm": n_perm,
        }

    perm_anc = run_perm("anc_recalled_prior", 1000)
    perm_dir = run_perm("direct_recalled_prior", 1000)
    return {"ancestor": perm_anc, "direct": perm_dir}


def run_matched_common_window_audit():
    df = pd.read_csv(RES_DIR / "surgical_did_quarterly_panel.csv")
    out = {}

    def summarize_window(sub, lo, hi):
        w = sub[(sub["quarter"] >= lo) & (sub["quarter"] <= hi)].copy()
        nq = len(w)
        tot = int(w["total"].sum())
        harm = int(w["harm"].sum())
        malf = int(w["Malfunction"].sum())
        dth = int(w["Death"].sum())
        inj = int(w["Injury"].sum())
        return {
            "n_qtr": nq,
            "total": tot,
            "harm": harm,
            "death": dth,
            "injury": inj,
            "malfunction": malf,
            "mean_qtr_total": round(tot / nq, 2),
            "mean_qtr_harm": round(harm / nq, 2),
            "mean_qtr_death": round(dth / nq, 2),
            "mean_qtr_malf": round(malf / nq, 2),
            "pooled_harm_pct": round(100.0 * harm / tot, 2) if tot else None,
            "mean_qtr_harm_pct": round(float(w["harm_pct"].mean()), 2),
        }

    series_map = {
        "STAPLERS_GDW_GAG": df[(df["spec"] == "primary_doe_stap_vs_lflfzp") & (df["treat"] == 1)],
        "GDW_ONLY": df[(df["spec"] == "sens_doe_gdw_only") & (df["treat"] == 1)],
        "GAG_ONLY": df[(df["spec"] == "sens_doe_gag_only") & (df["treat"] == 1)],
        "CTRL_LFL_FZP": df[(df["spec"] == "primary_doe_stap_vs_lflfzp") & (df["treat"] == 0)],
    }

    windows = {
        "impl_cut_2023Q1": ("2019Q3", "2022Q4", "2023Q1", "2026Q3"),
        "rule_cut_2021Q4": ("2019Q3", "2021Q3", "2021Q4", "2026Q3"),
    }

    for wname, (pre_lo, pre_hi, post_lo, post_hi) in windows.items():
        wres = {"windows": {"pre": f"{pre_lo}..{pre_hi}", "post": f"{post_lo}..{post_hi}"}, "series": {}, "did_log_counts_hac": {}}
        for sname, sub in series_map.items():
            pre_s = summarize_window(sub, pre_lo, pre_hi)
            post_s = summarize_window(sub, post_lo, post_hi)
            wres["series"][sname] = {
                "pre": pre_s,
                "post": post_s,
                "fold_qtr_total": round(post_s["mean_qtr_total"] / max(pre_s["mean_qtr_total"], 1e-6), 3),
                "fold_qtr_harm": round(post_s["mean_qtr_harm"] / max(pre_s["mean_qtr_harm"], 1e-6), 3),
                "fold_qtr_malf": round(post_s["mean_qtr_malf"] / max(pre_s["mean_qtr_malf"], 1e-6), 3),
                "pct_change_qtr_harm": round((post_s["mean_qtr_harm"] / max(pre_s["mean_qtr_harm"], 1e-6) - 1.0) * 100.0, 1),
                "pct_change_qtr_malf": round((post_s["mean_qtr_malf"] / max(pre_s["mean_qtr_malf"], 1e-6) - 1.0) * 100.0, 1),
                "delta_harm_share_pp": round(post_s["pooled_harm_pct"] - pre_s["pooled_harm_pct"], 2),
            }

        # Contemporaneously paired 29-quarter calendar differences (Y_treat,q - Y_ctrl,q)
        # with finite-sample lag-4 Newey-West HAC and t-distribution inference (fixes GPT-6.3 P0-02!)
        for label, treat_sub, ctrl_sub in [
            ("STAPLERS_GDW_GAG_vs_CTRL", series_map["STAPLERS_GDW_GAG"], series_map["CTRL_LFL_FZP"]),
            ("GDW_ONLY_vs_CTRL", series_map["GDW_ONLY"], series_map["CTRL_LFL_FZP"]),
            ("GAG_ONLY_vs_CTRL", series_map["GAG_ONLY"], series_map["CTRL_LFL_FZP"]),
            ("STAPLERS_vs_LFL_ONLY", df[(df["spec"] == "sens_doe_ctrl_lfl") & (df["treat"] == 1)], df[(df["spec"] == "sens_doe_ctrl_lfl") & (df["treat"] == 0)]),
            ("STAPLERS_vs_FZP_ONLY", df[(df["spec"] == "sens_doe_ctrl_fzp") & (df["treat"] == 1)], df[(df["spec"] == "sens_doe_ctrl_fzp") & (df["treat"] == 0)]),
            ("RECEIPT_CLOCK_vs_CTRL", df[(df["spec"] == "audit_rec_stap_vs_lflfzp") & (df["treat"] == 1)], df[(df["spec"] == "audit_rec_stap_vs_lflfzp") & (df["treat"] == 0)]),
        ]:
            tdf = treat_sub[(treat_sub["quarter"] >= pre_lo) & (treat_sub["quarter"] <= post_hi)].copy()
            cdf = ctrl_sub[(ctrl_sub["quarter"] >= pre_lo) & (ctrl_sub["quarter"] <= post_hi)].copy()
            mg = tdf.merge(cdf, on="quarter", suffixes=("_t", "_c")).sort_values("quarter").reset_index(drop=True)
            mg["post_g"] = (mg["quarter"] >= post_lo).astype(int)
            X = sm.add_constant(mg[["post_g"]])

            yd_harm = np.log(mg["harm_t"].astype(float) + 0.5) - np.log(mg["harm_c"].astype(float) + 0.5)
            yd_malf = np.log(mg["Malfunction_t"].astype(float) + 0.5) - np.log(mg["Malfunction_c"].astype(float) + 0.5)
            yd_pct = mg["harm_pct_t"].astype(float) - mg["harm_pct_c"].astype(float)

            m_harm = sm.OLS(yd_harm, X).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)
            m_malf = sm.OLS(yd_malf, X).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)
            m_pct = sm.OLS(yd_pct, X).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)

            def _irr(m):
                b = float(m.params["post_g"]); ci = m.conf_int().loc["post_g"].tolist(); p = float(m.pvalues["post_g"])
                return {
                    "irr": round(math.exp(b), 3),
                    "ci_low": round(math.exp(ci[0]), 3),
                    "ci_high": round(math.exp(ci[1]), 3),
                    "p": float(p),
                }

            b_p = float(m_pct.params["post_g"]); ci_p = m_pct.conf_int().loc["post_g"].tolist(); p_p = float(m_pct.pvalues["post_g"])
            wres["did_log_counts_hac"][label] = {
                "n_paired_quarters": int(len(mg)),
                "harm_count_did_irr": _irr(m_harm),
                "malf_count_did_irr": _irr(m_malf),
                "harm_share_did_pp": {
                    "est": round(b_p, 2),
                    "ci_low": round(ci_p[0], 2),
                    "ci_high": round(ci_p[1], 2),
                    "p": float(p_p),
                },
            }
        out[wname] = wres

    # Matched common-window (2019Q3-2026Q3) oncology-explicit vs benign/bariatric stapler narrative check
    with gzip.open(RAW_DIR / "fda_maude_narratives_8codes.json.gz", "rt") as f:
        narr = json.load(f)["results"]

    onco_re = re.compile(r"(lobectomy|segmentectomy|pneumonectomy|lung cancer|lung resection|colectomy|low anterior|rectosigmoid|colon cancer|rectal cancer|gastrectomy|gastric cancer|esophagectomy|pancreatectomy|whipple|hepatectomy|liver resection|nephrectomy|prostatectomy|cystectomy|cancer|carcinoma|malignant|malignancy|tumor|tumour|neoplasm|oncolog)", re.I)
    benign_re = re.compile(r"(sleeve gastrectomy|bariatric|gastric bypass|roux-en-y|cholecystectomy|gallbladder|appendectomy|hernia|fibroid|leiomyoma|benign)", re.I)

    def _to_qtr(dstr):
        s = str(dstr or "")
        if len(s) < 6 or not s[:6].isdigit():
            return None
        y = int(s[:4]); m = int(s[4:6])
        if not (1 <= m <= 12): return None
        return f"{y}Q{(m-1)//3 + 1}"

    # Evaluate matched post-ASR window (2019Q3-2026Q3) in GDW+GAG narratives
    cw_stats = {}
    for wlbl, lo, hi in [("post_asr_all_2019Q3_2026Q3", "2019Q3", "2026Q3"), ("post_asr_pre_2019Q3_2022Q4", "2019Q3", "2022Q4"), ("post_impl_2023Q1_2026Q3", "2023Q1", "2026Q3")]:
        o_h = o_m = b_h = b_m = 0
        for r in narr:
            if r.get("product_code") not in ("GDW", "GAG"):
                continue
            q = _to_qtr(r.get("date_of_event")) or _to_qtr(r.get("date_received"))
            if not q or not (lo <= q <= hi):
                continue
            txt = r.get("mdr_text") or ""
            et = r.get("event_type") or ""
            if et not in ("Death", "Injury", "Malfunction"):
                continue
            is_h = et in ("Death", "Injury")
            is_o = bool(onco_re.search(txt)) and not bool(benign_re.search(txt))
            is_b = bool(benign_re.search(txt)) and not bool(onco_re.search(txt))
            if is_o:
                if is_h: o_h += 1
                else: o_m += 1
            elif is_b:
                if is_h: b_h += 1
                else: b_m += 1
        or_v, p_v = fisher_exact([[o_h, o_m], [b_h, b_m]]) if (o_h + o_m > 0 and b_h + b_m > 0) else (float("nan"), float("nan"))
        cw_stats[wlbl] = {
            "onco_harm": o_h, "onco_malf": o_m, "onco_n": o_h + o_m,
            "onco_harm_pct": round(100.0 * o_h / max(o_h + o_m, 1), 2),
            "benign_harm": b_h, "benign_malf": b_m, "benign_n": b_h + b_m,
            "benign_harm_pct": round(100.0 * b_h / max(b_h + b_m, 1), 2),
            "fisher_or": round(float(or_v), 3) if np.isfinite(or_v) else None,
            "fisher_p": float(p_v) if np.isfinite(p_v) else None,
        }
    out["narrative_matched_window_onco_vs_benign"] = cw_stats
    return out


def fix_ref9_robotic_duplicate():
    fixed = []
    for rel in [
        "05_references/References.bib",
        "05_references/references_verified.csv",
        "05_references/references_pool_verified.json",
        "06_verification/References.bib",
        "06_verification/references_verified.csv",
        "06_verification/references_pool_verified.json",
    ]:
        p = WORK_DIR / rel
        if not p.exists():
            continue
        txt = p.read_text(encoding="utf-8")
        if "robotic robotic" in txt:
            p.write_text(txt.replace("robotic robotic", "robotic"), encoding="utf-8")
            fixed.append(rel)
    return fixed


def main():
    perm = run_two_sided_permutation()
    mw = run_matched_common_window_audit()
    fixed_refs = fix_ref9_robotic_duplicate()

    # Update master_results.json survival_510k.permutation_placebo_1000 & add matched_window_audit
    mr_path = RES_DIR / "master_results.json"
    mr = json.loads(mr_path.read_text(encoding="utf-8"))
    mr["survival_510k"]["permutation_placebo_1000"] = perm
    mr["matched_window_audit"] = mw
    mr_path.write_text(json.dumps(mr, ensure_ascii=False, indent=2), encoding="utf-8")

    out = {"permutation_two_sided": perm, "matched_common_window": mw, "fixed_ref9_files": fixed_refs}
    (RES_DIR / "matched_window_and_perm.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== STUDY TWO-SIDED PERMUTATION (G3-13 FIXED) ===")
    print("  Ancestor:", perm["ancestor"])
    print("  Direct:  ", perm["direct"])
    print("\n=== STUDY REF 9 FIXED FILES ===", fixed_refs)
    print("\n=== STUDY MATCHED COMMON WINDOW (2019Q3-2022Q4 vs 2023Q1-2026Q3) ===")
    w = mw["impl_cut_2023Q1"]
    for s, d in w["series"].items():
        print(f"  {s:18s}: harm/q {d['pre']['mean_qtr_harm']:6.1f} -> {d['post']['mean_qtr_harm']:6.1f} ({d['pct_change_qtr_harm']:+6.1f}%) | malf/q {d['pre']['mean_qtr_malf']:6.1f} -> {d['post']['mean_qtr_malf']:6.1f} ({d['pct_change_qtr_malf']:+6.1f}%, {d['fold_qtr_malf']}x) | harm% {d['pre']['pooled_harm_pct']:5.2f}% -> {d['post']['pooled_harm_pct']:5.2f}% ({d['delta_harm_share_pp']:+.2f} pp)")
    print("  DiD HAC (2019Q3-2026Q3, cut 2023Q1):")
    for k, v in w["did_log_counts_hac"].items():
        print(f"    {k}: harm_IRR={v['harm_count_did_irr']}, malf_IRR={v['malf_count_did_irr']}, share_DiD={v['harm_share_did_pp']}")
    print("\n=== STUDY NARRATIVE MATCHED COMMON WINDOW (ONCO vs BENIGN) ===")
    for k, v in mw["narrative_matched_window_onco_vs_benign"].items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
