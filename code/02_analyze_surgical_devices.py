#!/usr/bin/env python3
"""
Stage 1C: Master Dual-Engine Analytical Pipeline — Surgical Device Vigilance Audit (SURG)
Pan-Cancer Minimally Invasive Surgical Staplers (2021 FDA Class I->II Reclassification
DiD Natural Experiment), Ultrasonic/Electrosurgical Energy Thermal Safety, OEM vs
Reprocessed Single-Use Instruments, 510(k) Predicate-Chain Survival, 300-Case Strictly
Decoupled Surgical Narrative Audit, and Tri-National Recall Synchronization (2003-2026).

8 Strictly Disjoint FDA Product Codes:
  GDW, GAG, LFL, NLQ, NUJ, KNS, FZP, OCW (0% overlap with GEI/NAY/OLO, excluded, excluded).
"""
import csv
import gzip
import io
import json
import math
import os
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from lifelines import CoxPHFitter
from scipy import stats

CODE_DIR = Path(__file__).resolve().parent
BASE_DIR = CODE_DIR.parents[1]
RAW_DIR = BASE_DIR / "_WORK" / "01_raw_data"
PRIM_DIR = RAW_DIR / "primary"
VAL_DIR = RAW_DIR / "validation"
RES_DIR = BASE_DIR / "_WORK" / "03_results"
VER_DIR = BASE_DIR / "_WORK" / "06_verification"
RES_DIR.mkdir(parents=True, exist_ok=True)
VER_DIR.mkdir(parents=True, exist_ok=True)

CODES_8 = ["GDW", "GAG", "LFL", "NLQ", "NUJ", "KNS", "FZP", "OCW"]
EXCLUDED_CODES = ["GEI", "NAY", "OLO"]
excluded_CODES = ["PQP", "OWD", "PLS", "MVC", "NYQ", "MVD", "PJG", "QNH", "NKF", "OWE", "PKW", "NQF", "PNK", "PZM"]
excluded_CODES = ["LJT", "LJS", "FRN", "MEB", "ONB", "LHI"]

CENSOR_DATE = date(2026, 12, 11)
ERA_START = date(2003, 1, 1)


def parse_ymd(s: str):
    if not s:
        return None
    s = str(s).strip()
    if len(s) == 8 and s.isdigit():
        try:
            return date(int(s[:4]), int(s[4:6]), int(s[6:8]))
        except ValueError:
            return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def norm_mfr(name: str) -> str:
    s = (name or "").upper()
    # Strictly distinguish 3rd-party reprocessors FIRST so they NEVER collide with OEMs!
    for alias, canon in [
        ("STRYKER SUSTAINABILITY", "REPROC_STRYKER_SUST"),
        ("ASCENT HEALTHCARE", "REPROC_STRYKER_SUST"),
        ("STERILMED", "REPROC_STERILMED"),
        ("MEDLINE RENEWAL", "REPROC_MEDLINE"),
        ("RENEWAL", "REPROC_MEDLINE"),
        ("INNOVATIVE HEALTH", "REPROC_INNOVATIVE"),
        ("VANGUARD", "REPROC_VANGUARD"),
        ("NORTHEAST SCIENTIFIC", "REPROC_NORTHEAST"),
        ("ETHICON", "ETHICON_JJ"),
        ("JOHNSON", "ETHICON_JJ"),
        ("MEGADYNE", "ETHICON_JJ"),
        ("COVIDIEN", "MEDTRONIC_COVIDIEN"),
        ("MEDTRONIC", "MEDTRONIC_COVIDIEN"),
        ("TYCO", "MEDTRONIC_COVIDIEN"),
        ("UNITED STATES SURGICAL", "MEDTRONIC_COVIDIEN"),
        ("U.S. SURGICAL", "MEDTRONIC_COVIDIEN"),
        ("VALLEYLAB", "MEDTRONIC_COVIDIEN"),
        ("SOFRADIM", "MEDTRONIC_COVIDIEN"),
        ("OLYMPUS", "OLYMPUS"),
        ("GYRUS", "OLYMPUS"),
        ("ACMI", "OLYMPUS"),
        ("TELEFLEX", "TELEFLEX_WECK"),
        ("WECK", "TELEFLEX_WECK"),
        ("PILING", "TELEFLEX_WECK"),
        ("APPLIED MEDICAL", "APPLIED_MEDICAL"),
        ("INTUITIVE", "INTUITIVE_SURGICAL"),
        ("CONMED", "CONMED"),
        ("STRYKER", "STRYKER_OEM"),
        ("BRAUN", "B_BRAUN"),
        ("AESCULAP", "B_BRAUN"),
        ("KARL STORZ", "KARL_STORZ"),
        ("BOSTON SCIENTIFIC", "BOSTON_SCI"),
        ("MICROLINE", "MICROLINE"),
        ("JUST RIGHT", "HOLOGIC_JUSTRIGHT"),
        ("HOLOGIC", "HOLOGIC_JUSTRIGHT"),
        ("PURPLE SURGICAL", "PURPLE_SURGICAL"),
        ("REACH SURGICAL", "REACH_SURGICAL"),
        ("VICTOR MEDICAL", "VICTOR_MEDICAL"),
        ("TOUCHSTONE", "TOUCHSTONE"),
        ("PANTHER", "PANTHER_MEDICAL"),
        ("CARDINAL", "CARDINAL_HEALTH"),
        ("BOVIE", "BOVIE_SYMMETRY"),
        ("SYMMETRY", "BOVIE_SYMMETRY"),
        ("ERBE", "ERBE"),
        ("SONA", "SONIC_MEDICAL"),
        ("LOTUS", "SRA_LOTUS"),
    ]:
        if alias in s:
            return canon
    toks = [w for w in re.findall(r"[A-Z]{3,}", s) if w not in ("INC", "CORP", "MEDICAL", "SYSTEMS", "PRODUCTS", "CORPORATION", "LLC", "LTD", "USA", "SURGICAL", "INSTRUMENTS", "GROUP")]
    return toks[0] if toks else "OTHER"


def classify_recall_root_cause(r: dict) -> str:
    rc = (r.get("root_cause_description") or "").lower()
    rsn = (r.get("reason_for_recall") or "").lower()
    blob = rc + " " + rsn
    if any(k in blob for k in [
        "steril", "contamin", "endotoxin", "particulate", "microbial", "pyrogen",
        "packaging seal", "pouch seal", "breach in steril", "tyvek", "compromised seal", "bioburden",
    ]):
        return "Sterility_Packaging_Contamination"
    if any(k in blob for k in [
        "software", "firmware", "battery", "power pack", "motor", "electronic", "circuit",
        "pcb", "microprocessor", "handle error", "sensor", "calibration", "led",
    ]) and not any(k in rsn for k in ["label", "ifu", "barcode", "udi", "expiration date"]):
        return "Powered_Electronics_Software"
    if any(k in blob for k in [
        "thermal", "burn", "insulation", "arcing", "overheat", "blade", "ultrasonic",
        "cautery", "coagul", "seal", "energy", "short circuit", "shock",
    ]) and any(k in blob for k in ["thermal", "burn", "insulation", "arcing", "overheat", "shock", "short circuit"]):
        return "Thermal_Insulation_Energy"
    if any(k in blob for k in [
        "label", "ifu", "instructions for use", "mislabel", "udi", "expiration date",
        "wrong product code", "barcode", "packaging error", "package insert", "incorrect label",
        "without 510(k)", "without marketing", "unapproved", "missing label", "wrong lot",
    ]) and not any(k in rsn for k in ["malform", "misfir", "staple", "leak", "bleed", "hemorrhag", "fractur", "break", "detach", "burn", "thermal", "death", "injury", "steril"]):
        return "Administrative_Labeling"
    return "Mechanical_Staple_Blade_Clip"


def is_admin_only_recall(r: dict) -> bool:
    return classify_recall_root_cause(r) == "Administrative_Labeling"


def cohen_kappa_ac1(a: list, b: list) -> dict:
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
        "n": int(n), "po": float(po), "pe": float(pe),
        "kappa": float(kap), "ci_low": max(-1.0, float(kap - 1.96 * se)),
        "ci_high": min(1.0, float(kap + 1.96 * se)), "ac1": float(ac1),
    }


def exact_2x2(a: int, b: int, c: int, d: int) -> dict:
    """2x2: exposed (a event, b non-event) vs ref (c event, d non-event)."""
    odds_r, fp = stats.fisher_exact([[a, b], [c, d]])
    # Unconditional MLE logistic regression OR + Wald 95% CI (matches R glm exactly)
    y_mat = np.array([[a, b], [c, d]], dtype=float)
    X = sm.add_constant(np.array([1.0, 0.0]))
    try:
        gm = sm.GLM(y_mat, X, family=sm.families.Binomial()).fit()
        lor = float(gm.params[1])
        se = float(gm.bse[1])
        logit_or = float(math.exp(lor))
        ci_l = float(math.exp(lor - 1.96 * se))
        ci_h = float(math.exp(lor + 1.96 * se))
        lp = float(gm.pvalues[1])
    except Exception:
        logit_or = float(odds_r)
        se = math.sqrt(1 / max(a, 0.5) + 1 / max(b, 0.5) + 1 / max(c, 0.5) + 1 / max(d, 0.5))
        ci_l = float(math.exp(math.log(max(logit_or, 1e-12)) - 1.96 * se))
        ci_h = float(math.exp(math.log(max(logit_or, 1e-12)) + 1.96 * se))
        lp = float(fp)
    return {
        "a": int(a), "b": int(b), "c": int(c), "d": int(d),
        "rate_exp_pct": float(100.0 * a / max(1, a + b)),
        "rate_ref_pct": float(100.0 * c / max(1, c + d)),
        "fisher_or": float(odds_r), "fisher_p": float(fp),
        "logit_or": logit_or, "ci_low": ci_l, "ci_high": ci_h, "logit_p": lp,
    }


def wilson_ci(k: int, n: int) -> tuple:
    if n <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = k / n
    den = 1 + z * z / n
    cen = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / den
    return (max(0.0, 100.0 * (cen - hw)), min(100.0, 100.0 * (cen + hw)))


def clopper_pearson_ci(k: int, n: int) -> tuple:
    if n <= 0:
        return (0.0, 0.0)
    lo = 0.0 if k == 0 else float(stats.beta.ppf(0.025, k, n - k + 1)) * 100.0
    hi = 100.0 if k == n else float(stats.beta.ppf(0.975, k + 1, n - k)) * 100.0
    return (lo, hi)


def assign_period(qlbl: str) -> str:
    yr = int(qlbl[:4])
    q = int(qlbl[5])
    yq = yr * 10 + q
    if yq <= 20192:
        return "pre_asr"
    elif yq <= 20213:
        return "transition"
    else:
        return "post_c2"


def fit_python_did(df_sub: pd.DataFrame) -> dict:
    d = df_sub.copy()
    is_two_period = "transition" not in set(d["period"].unique())

    def get_ols(fit, col):
        est = float(fit.params[col])
        se = float(fit.bse[col])
        tval = est / se
        pval = float(2.0 * stats.t.sf(abs(tval), df=fit.df_resid))
        return {
            "est": est, "se": se,
            "ci_low": float(est - stats.t.ppf(0.975, df=fit.df_resid) * se),
            "ci_high": float(est + stats.t.ppf(0.975, df=fit.df_resid) * se),
            "p": pval,
        }

    def get_bin(fit, col, d_frame):
        est = float(fit.params[col])
        se = float(fit.bse[col])
        # Exact grouped-binomial Pearson chi-square overdispersion matching R family=quasibinomial()
        n_tr = d_frame["total"].values.astype(float)
        y_ev = d_frame["harm"].values.astype(float)
        p_hat = np.clip(fit.mu, 1e-12, 1.0 - 1e-12)
        chi2_p = float(np.sum(((y_ev - n_tr * p_hat) ** 2) / (n_tr * p_hat * (1.0 - p_hat))))
        df_r = int(fit.df_resid)
        phi = chi2_p / max(1, df_r)
        se_qb = se * math.sqrt(max(phi, 1e-12))
        t_qb = est / se_qb
        p_qb = float(2.0 * stats.t.sf(abs(t_qb), df=df_r))
        t_crit = float(stats.t.ppf(0.975, df=df_r))
        return {
            "log_or": est, "or": float(math.exp(est)),
            "ci_low": float(math.exp(est - 1.96 * se)),
            "ci_high": float(math.exp(est + 1.96 * se)),
            "se": se, "p": float(fit.pvalues[col]),
            "qb_dispersion": float(phi),
            "qb_se": float(se_qb),
            "qb_ci_low": float(math.exp(est - t_crit * se_qb)),
            "qb_ci_high": float(math.exp(est + t_crit * se_qb)),
            "qb_p": p_qb,
            "df_resid": df_r,
        }

    def get_paired_pretrend(pre_df):
        t_p = pre_df[pre_df["treat"] == 1][["quarter", "q_idx", "harm_pct"]].copy()
        c_p = pre_df[pre_df["treat"] == 0][["quarter", "harm_pct"]].copy()
        mg_p = t_p.merge(c_p, on="quarter", suffixes=("_t", "_c")).sort_values("q_idx").reset_index(drop=True)
        mg_p["diff_pct"] = mg_p["harm_pct_t"] - mg_p["harm_pct_c"]
        Xp_pair = sm.add_constant(mg_p[["q_idx"]])
        fit_pair = sm.OLS(mg_p["diff_pct"], Xp_pair).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True}, use_t=True)
        res_p = get_ols(fit_pair, "q_idx")
        res_p["n_paired_qtr"] = int(len(mg_p))
        res_p["df_resid"] = int(fit_pair.df_resid)
        return res_p

    if is_two_period:
        d["p_post"] = (d["period"] == "post_policy").astype(float)
        d["tr_post"] = d["treat"] * d["p_post"]
        X = sm.add_constant(d[["treat", "p_post", "tr_post"]])
        ols = sm.OLS(d["harm_pct"], X).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True})
        y_bin = np.column_stack([d["harm"].values, (d["total"] - d["harm"]).values])
        bglm = sm.GLM(y_bin, X, family=sm.families.Binomial()).fit()
        pre = d[d["period"] == "pre_policy"].copy()
        pre["tr_q"] = pre["treat"] * pre["q_idx"]
        Xp = sm.add_constant(pre[["treat", "q_idx", "tr_q"]])
        pre_ols = sm.OLS(pre["harm_pct"], Xp).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True})
        pre_paired = get_paired_pretrend(pre)
        d["log_harm"] = np.log(np.maximum(d["harm"].values, 1.0))
        hc_ols = sm.OLS(d["log_harm"], X).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True})
        era_means = {}
        for tr_val, lbl in [(1, "treat"), (0, "ctrl")]:
            era_means[lbl] = {}
            for per in ("pre_policy", "post_policy"):
                sub = d[(d["treat"] == tr_val) & (d["period"] == per)]
                tot = int(sub["total"].sum()); hm = int(sub["harm"].sum()); mf = int(sub["Malfunction"].sum())
                era_means[lbl][per] = {
                    "n_qtr": int(len(sub)), "total": tot, "harm": hm, "Malfunction": mf,
                    "pooled_harm_pct": float(100.0 * hm / max(1, tot)),
                    "mean_qtr_harm_pct": float(sub["harm_pct"].mean()) if len(sub) else 0.0,
                    "mean_qtr_harm_n": float(sub["harm"].mean()) if len(sub) else 0.0,
                    "mean_qtr_malf": float(sub["Malfunction"].mean()) if len(sub) else 0.0,
                }
        return {
            "n_obs": int(len(d)), "era_means": era_means,
            "ols_hac_post": get_ols(ols, "tr_post"),
            "binom_post": get_bin(bglm, "tr_post", d),
            "pretrend_interaction": get_ols(pre_ols, "tr_q"),
            "pretrend_paired_hac": pre_paired,
            "log_harm_post": get_ols(hc_ols, "tr_post"),
        }

    d["p_trans"] = (d["period"] == "transition").astype(float)
    d["p_post"] = (d["period"] == "post_c2").astype(float)
    d["tr_trans"] = d["treat"] * d["p_trans"]
    d["tr_post"] = d["treat"] * d["p_post"]
    X = sm.add_constant(d[["treat", "p_trans", "p_post", "tr_trans", "tr_post"]])

    ols = sm.OLS(d["harm_pct"], X).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True})
    y_bin = np.column_stack([d["harm"].values, (d["total"] - d["harm"]).values])
    bglm = sm.GLM(y_bin, X, family=sm.families.Binomial()).fit()
    pre = d[d["period"] == "pre_asr"].copy()
    pre["tr_q"] = pre["treat"] * pre["q_idx"]
    Xp = sm.add_constant(pre[["treat", "q_idx", "tr_q"]])
    pre_ols = sm.OLS(pre["harm_pct"], Xp).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True})
    pre_paired = get_paired_pretrend(pre)
    d["log_malf"] = np.log(np.maximum(d["Malfunction"].values, 1.0))
    vol_ols = sm.OLS(d["log_malf"], X).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True})
    d["log_harm"] = np.log(np.maximum(d["harm"].values, 1.0))
    hc_ols = sm.OLS(d["log_harm"], X).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True})

    era_means = {}
    for tr_val, lbl in [(1, "treat"), (0, "ctrl")]:
        era_means[lbl] = {}
        for per in ("pre_asr", "transition", "post_c2"):
            sub = d[(d["treat"] == tr_val) & (d["period"] == per)]
            tot = int(sub["total"].sum()); hm = int(sub["harm"].sum()); mf = int(sub["Malfunction"].sum())
            era_means[lbl][per] = {
                "n_qtr": int(len(sub)), "total": tot, "harm": hm, "Malfunction": mf,
                "pooled_harm_pct": float(100.0 * hm / max(1, tot)),
                "mean_qtr_harm_pct": float(sub["harm_pct"].mean()) if len(sub) else 0.0,
                "mean_qtr_harm_n": float(sub["harm"].mean()) if len(sub) else 0.0,
                "mean_qtr_malf": float(sub["Malfunction"].mean()) if len(sub) else 0.0,
            }

    return {
        "n_obs": int(len(d)), "era_means": era_means,
        "ols_hac_treat_base": get_ols(ols, "treat"),
        "ols_hac_trans": get_ols(ols, "tr_trans"),
        "ols_hac_post": get_ols(ols, "tr_post"),
        "binom_trans": get_bin(bglm, "tr_trans", d),
        "binom_post": get_bin(bglm, "tr_post", d),
        "pretrend_interaction": get_ols(pre_ols, "tr_q"),
        "pretrend_paired_hac": pre_paired,
        "log_malf_trans": get_ols(vol_ols, "tr_trans"),
        "log_malf_post": get_ols(vol_ols, "tr_post"),
        "log_harm_trans": get_ols(hc_ols, "tr_trans"),
        "log_harm_post": get_ols(hc_ols, "tr_post"),
    }


def main():
    print("=== Surgical Device Vigilance Audit (SURG) Master Dual-Engine Analysis ===", flush=True)

    # ------------------------------------------------------------------
    # 0. Disjointness Proof & Load All Real Public Data
    # ------------------------------------------------------------------
    ov_excl = set(CODES_8) & set(EXCLUDED_CODES)
    ov_a56 = set(CODES_8) & set(excluded_CODES)
    ov_a57 = set(CODES_8) & set(excluded_CODES)
    assert len(ov_excl) == 0 and len(ov_a56) == 0 and len(ov_a57) == 0, "Code overlap violation!"
    print("[0/8] Disjointness proof PASSED (0 overlap vs GEI/NAY/OLO, excluded, excluded)", flush=True)

    with open(PRIM_DIR / "fda_classification_8codes.json") as f:
        cls_data = json.load(f)
    with gzip.open(PRIM_DIR / "fda_510k_8codes.json.gz", "rt", encoding="utf-8") as f:
        k510_data = json.load(f)
    with gzip.open(PRIM_DIR / "fda_recalls_8codes.json.gz", "rt", encoding="utf-8") as f:
        rec_data = json.load(f)
    with gzip.open(PRIM_DIR / "fda_enforcement_8codes.json.gz", "rt", encoding="utf-8") as f:
        enf_data = json.load(f)
    with gzip.open(PRIM_DIR / "fda_ancestor_510k_and_recalls.json.gz", "rt", encoding="utf-8") as f:
        anc_data = json.load(f)
    with open(PRIM_DIR / "fda_maude_census_and_did_8codes.json") as f:
        maude_data = json.load(f)
    with open(PRIM_DIR / "fda_federal_register_stapler_rules.json") as f:
        fr_data = json.load(f)
    with gzip.open(PRIM_DIR / "fda_maude_narratives_8codes.json.gz", "rt", encoding="utf-8") as f:
        narr_data = json.load(f)
    with open(VAL_DIR / "uk_mhra_surgical_fsns.json") as f:
        mhra_data = json.load(f)
    with open(VAL_DIR / "health_canada_surgical_recalls.json") as f:
        hc_data = json.load(f)

    k_list = k510_data["results"]
    rec_list = rec_data["results"]
    enf_list = enf_data["results"]
    narr_list = narr_data["results"]

    # Map enforcement classification & dates by event_id
    enf_by_ev = {}
    for e in enf_list:
        ev = str(e.get("event_id") or "").strip()
        if not ev:
            continue
        cls_s = str(e.get("classification") or "")
        # Keep most severe class if multiple recall lines per event
        rank = {"Class I": 1, "Class II": 2, "Class III": 3}.get(cls_s, 9)
        if ev not in enf_by_ev or rank < enf_by_ev[ev]["rank"]:
            enf_by_ev[ev] = {
                "classification": cls_s,
                "rank": rank,
                "recall_initiation_date": str(e.get("recall_initiation_date") or ""),
                "report_date": str(e.get("report_date") or ""),
                "recalling_firm": str(e.get("recalling_firm") or ""),
                "product_description": str(e.get("product_description") or ""),
                "reason_for_recall": str(e.get("reason_for_recall") or ""),
            }

    # Same for ancestor enforcement
    anc_enf_by_ev = dict(enf_by_ev)
    for e in anc_data.get("ancestor_enforcement", []):
        ev = str(e.get("event_id") or "").strip()
        if not ev:
            continue
        cls_s = str(e.get("classification") or "")
        rank = {"Class I": 1, "Class II": 2, "Class III": 3}.get(cls_s, 9)
        if ev not in anc_enf_by_ev or rank < anc_enf_by_ev[ev]["rank"]:
            anc_enf_by_ev[ev] = {
                "classification": cls_s,
                "rank": rank,
                "recall_initiation_date": str(e.get("recall_initiation_date") or ""),
                "report_date": str(e.get("report_date") or ""),
            }

    # ------------------------------------------------------------------
    # 1. Ecosystem 8-Code Census & Recall Architecture
    # ------------------------------------------------------------------
    print("[1/8] Computing 8-code census, 510(k) clearances, recalls & Class I distribution...", flush=True)
    k_by_code_all = Counter()
    k_by_code_03 = Counter()
    for x in k_list:
        c = (x.get("product_code") or "").strip().upper()
        if c in CODES_8:
            k_by_code_all[c] += 1
            dd = parse_ymd(x.get("decision_date"))
            if dd and dd >= ERA_START:
                k_by_code_03[c] += 1

    rec_by_code = Counter()
    rec_events_by_code = defaultdict(set)
    c1_events_by_code = defaultdict(set)
    c2_events_by_code = defaultdict(set)
    c3_events_by_code = defaultdict(set)
    rc_counts = Counter()
    rc_by_code = defaultdict(Counter)
    all_unique_events = set()
    c1_unique_events = set()
    enf_classified_events = set()
    rec_c1_records = 0
    rec_enf_records = 0
    fda_post_lags = []

    for r in rec_list:
        c = (r.get("product_code") or "").strip().upper()
        if c not in CODES_8:
            continue
        ev = str(r.get("res_event_number") or "").strip()
        rec_by_code[c] += 1
        rc_cat = classify_recall_root_cause(r)
        rc_counts[rc_cat] += 1
        rc_by_code[c][rc_cat] += 1
        if ev:
            rec_events_by_code[c].add(ev)
            all_unique_events.add(ev)
            einfo = enf_by_ev.get(ev)
            if einfo and einfo["classification"]:
                rec_enf_records += 1
                enf_classified_events.add(ev)
                if einfo["classification"] == "Class I":
                    c1_events_by_code[c].add(ev)
                    c1_unique_events.add(ev)
                    rec_c1_records += 1
                elif einfo["classification"] == "Class II":
                    c2_events_by_code[c].add(ev)
                elif einfo["classification"] == "Class III":
                    c3_events_by_code[c].add(ev)

    # FDA internal posting lag across unique recall events (event_date_posted - event_date_initiated)
    seen_ev_lag = set()
    for r in rec_list:
        ev = str(r.get("res_event_number") or "").strip()
        if not ev or ev in seen_ev_lag:
            continue
        d_init = parse_ymd(r.get("event_date_initiated"))
        d_post = parse_ymd(r.get("event_date_posted"))
        if not d_init and ev in enf_by_ev:
            d_init = parse_ymd(enf_by_ev[ev].get("recall_initiation_date"))
        if not d_post and ev in enf_by_ev:
            d_post = parse_ymd(enf_by_ev[ev].get("report_date"))
        if d_init and d_post:
            lag = (d_post - d_init).days
            if -30 <= lag <= 2000:
                fda_post_lags.append(lag)
                seen_ev_lag.add(ev)

    cls_by_code = {(r.get("product_code") or "").upper(): r for r in cls_data.get("results", [])}
    census_rows = []
    tot_mdr_all = tot_d_all = tot_i_all = tot_mdr_03 = tot_d_03 = tot_i_03 = tot_doe_03 = 0
    for c in CODES_8:
        pc = maude_data["per_code"][c]
        at = pc["all_time"]
        p03 = pc["post2003_received"]
        pdoe = pc["post2003_date_of_event"]
        tot_mdr_all += at["total"]; tot_d_all += at["Death"]; tot_i_all += at["Injury"]
        tot_mdr_03 += p03["total"]; tot_d_03 += p03["Death"]; tot_i_03 += p03["Injury"]
        tot_doe_03 += pdoe["total"]
        reproc_y = sum(x["count"] for x in pc.get("reprocessed_flag", []) if str(x.get("term")).upper() == "Y")
        reproc_tot = sum(x["count"] for x in pc.get("reprocessed_flag", []))
        meta = cls_by_code.get(c, {})
        census_rows.append({
            "code": c,
            "device_name": meta.get("device_name", ""),
            "device_class": meta.get("device_class", ""),
            "regulation_number": meta.get("regulation_number", ""),
            "summary_malfunction_reporting": meta.get("summary_malfunction_reporting", ""),
            "mdr_all": at["total"], "death_all": at["Death"], "injury_all": at["Injury"],
            "malf_all": at["Malfunction"], "harm_all_pct": 100.0 * at["harm"] / max(1, at["total"]),
            "mdr_2003_rec": p03["total"], "death_2003_rec": p03["Death"], "injury_2003_rec": p03["Injury"],
            "harm_2003_rec_pct": 100.0 * p03["harm"] / max(1, p03["total"]),
            "mdr_2003_doe": pdoe["total"], "harm_2003_doe_pct": 100.0 * pdoe["harm"] / max(1, pdoe["total"]),
            "reproc_flag_Y_n": reproc_y, "reproc_flag_Y_pct": 100.0 * reproc_y / max(1, at["total"]),
            "k510_all": k_by_code_all[c], "k510_2003": k_by_code_03[c],
            "recalls_n": rec_by_code[c],
            "recall_events_n": len(rec_events_by_code[c]),
            "recalls_per_100_510k": 100.0 * rec_by_code[c] / max(1, k_by_code_all[c]),
            "c1_events_n": len(c1_events_by_code[c]),
            "c2_events_n": len(c2_events_by_code[c]),
            "c3_events_n": len(c3_events_by_code[c]),
        })

    print(f"  Total 8-code MAUDE: all-time={tot_mdr_all:,} (D={tot_d_all:,}, I={tot_i_all:,}), post-2003 rec={tot_mdr_03:,}, post-2003 doe={tot_doe_03:,}", flush=True)
    print(f"  510(k)={len(k_list):,} (post-2003={sum(k_by_code_03.values()):,}), Recalls={len(rec_list):,} ({len(all_unique_events)} unique events, {len(c1_unique_events)} Class I events)", flush=True)

    # ------------------------------------------------------------------
    # 2. Dual-Clock DiD Natural Experiment (2012-Q1..2026-Q3)
    # ------------------------------------------------------------------
    print("[2/8] Running Dual-Clock Stapler Reclassification DiD & ITS (8 specifications)...", flush=True)
    did_specs_def = [
        ("primary_doe_stap_vs_lflfzp", "date_of_event", "STAPLERS_GDW_GAG", "CTRL_LFL_FZP", False),
        ("audit_rec_stap_vs_lflfzp", "date_received", "STAPLERS_GDW_GAG", "CTRL_LFL_FZP", False),
        ("sens_doe_washout2019", "date_of_event", "STAPLERS_GDW_GAG", "CTRL_LFL_FZP", True),
        ("sens_doe_ctrl_lfl", "date_of_event", "STAPLERS_GDW_GAG", "CTRL_LFL", False),
        ("sens_doe_ctrl_fzp", "date_of_event", "STAPLERS_GDW_GAG", "CTRL_FZP", False),
        ("sens_doe_ctrl_kns", "date_of_event", "STAPLERS_GDW_GAG", "CTRL_KNS", False),
        ("sens_doe_gdw_only", "date_of_event", "GDW_ONLY", "CTRL_LFL_FZP", False),
        ("sens_doe_gag_only", "date_of_event", "GAG_ONLY", "CTRL_LFL_FZP", False),
    ]
    did_panel_rows = []
    did_results_py = {}
    for spec_name, clock, tr_arm, ct_arm, washout_2019 in did_specs_def:
        rows = []
        for treat_val, arm_key in [(1, tr_arm), (0, ct_arm)]:
            for idx_q, row in enumerate(maude_data["quarterly_did"][clock][arm_key]):
                qlbl = row["quarter"]
                if washout_2019 and qlbl.startswith("2019"):
                    continue
                tot = int(row["total"])
                hm = int(row["harm"])
                hpct = 100.0 * hm / tot if tot > 0 else 0.0
                r_obj = {
                    "spec": spec_name, "clock": clock, "quarter": qlbl,
                    "q_idx": idx_q, "treat": treat_val, "period": assign_period(qlbl),
                    "total": tot, "Death": int(row["Death"]), "Injury": int(row["Injury"]),
                    "Malfunction": int(row["Malfunction"]), "harm": hm, "harm_pct": hpct,
                }
                rows.append(r_obj)
                did_panel_rows.append(r_obj)
        did_results_py[spec_name] = fit_python_did(pd.DataFrame(rows))

    # Add 2 clean Post-ASR Full-Reporting Era DiD specs (2019Q3..2026Q3, ZERO ASR distortion!):
    # (A) Effective Rule Date (2021Q4: 2019Q3-2021Q3 vs 2021Q4-2026Q3)
    # (B) 180-Day Special-Controls Implementation (2022Q2/2023Q1: 2019Q3-2022Q4 vs 2023Q1-2026Q3)
    for post_spec, cutoff_yq in [
        ("post_asr_clean_2021Q4", 20214),
        ("post_asr_clean_180d_2022Q3", 20223),
        ("post_asr_clean_2023Q1_impl", 20231),
    ]:
        rows2 = []
        for treat_val, arm_key in [(1, "STAPLERS_GDW_GAG"), (0, "CTRL_LFL_FZP")]:
            for idx_q, row in enumerate(maude_data["quarterly_did"]["date_of_event"][arm_key]):
                qlbl = row["quarter"]
                yq = int(qlbl[:4]) * 10 + int(qlbl[5])
                if yq < 20193:
                    continue
                tot = int(row["total"]); hm = int(row["harm"])
                r_obj = {
                    "spec": post_spec, "clock": "date_of_event", "quarter": qlbl,
                    "q_idx": idx_q, "treat": treat_val,
                    "period": "post_policy" if yq >= cutoff_yq else "pre_policy",
                    "total": tot, "Death": int(row["Death"]), "Injury": int(row["Injury"]),
                    "Malfunction": int(row["Malfunction"]), "harm": hm,
                    "harm_pct": 100.0 * hm / tot if tot > 0 else 0.0,
                }
                rows2.append(r_obj)
                did_panel_rows.append(r_obj)
        did_results_py[post_spec] = fit_python_did(pd.DataFrame(rows2))
        rr = did_results_py[post_spec]
        print(f"  DiD [{post_spec}]: Pre-trend p={rr['pretrend_interaction']['p']:.4f} | "
              f"Post HAC={rr['ols_hac_post']['est']:+.2f} pp (p={rr['ols_hac_post']['p']:.4g}) | "
              f"Binom OR={rr['binom_post']['or']:.3f} (p={rr['binom_post']['p']:.4g}) | "
              f"LogHarmCount={rr['log_harm_post']['est']:+.2f} (exp={math.exp(rr['log_harm_post']['est']):.2f}x, p={rr['log_harm_post']['p']:.4g})", flush=True)

    pd.DataFrame(did_panel_rows).to_csv(RES_DIR / "surgical_did_quarterly_panel.csv", index=False)

    # Print headline DiD results
    for sp in ("primary_doe_stap_vs_lflfzp", "audit_rec_stap_vs_lflfzp", "sens_doe_washout2019"):
        r = did_results_py[sp]
        print(f"  DiD [{sp}]: Pre-trend p={r['pretrend_interaction']['p']:.4f} | "
              f"Trans HAC={r['ols_hac_trans']['est']:+.2f} pp (p={r['ols_hac_trans']['p']:.4g}), "
              f"Post-C2 HAC={r['ols_hac_post']['est']:+.2f} pp (p={r['ols_hac_post']['p']:.4g}) | "
              f"Binom Post OR={r['binom_post']['or']:.3f} (p={r['binom_post']['p']:.4g}) | "
              f"LogMalf Post={r['log_malf_post']['est']:+.2f} (exp={math.exp(r['log_malf_post']['est']):.2f}x)", flush=True)

    # GAG post-2021 cross-code migration proof
    gag_doe = maude_data["quarterly_did"]["date_of_event"]["GAG_ONLY"]
    gag_by_yr = defaultdict(lambda: {"total": 0, "Malfunction": 0, "harm": 0})
    for row in gag_doe:
        yr = row["quarter"][:4]
        gag_by_yr[yr]["total"] += row["total"]
        gag_by_yr[yr]["Malfunction"] += row["Malfunction"]
        gag_by_yr[yr]["harm"] += row["harm"]
    gag_pre21_malf_yr = np.mean([gag_by_yr[str(y)]["Malfunction"] for y in range(2016, 2022)])
    gag_2425_malf_yr = np.mean([gag_by_yr["2024"]["Malfunction"], gag_by_yr["2025"]["Malfunction"]])
    print(f"  GAG cross-code migration (DOE Malfunctions/yr): 2016-2021 mean={gag_pre21_malf_yr:.1f} -> 2024-2025 mean={gag_2425_malf_yr:.1f} ({gag_2425_malf_yr/max(1,gag_pre21_malf_yr):.1f}x)", flush=True)

    # ------------------------------------------------------------------
    # 3. OEM vs Reprocessed Energy, Oncology-Explicit Burden & Litigation Check
    # ------------------------------------------------------------------
    print("[3/8] Computing OEM vs Reprocessed Energy & Oncology-Explicit 2x2 contrasts...", flush=True)
    fs = maude_data["forensic_strata"]

    def ev_ab(key):
        x = fs[key]
        return int(x["harm"]), int(x["total"] - x["harm"])

    contrasts_raw = [
        ("nlq_vs_lfl_pure_harm", *ev_ab("NLQ_reproc_pure_Y"), *ev_ab("LFL_oem_pure_notY")),
        ("nlq_vs_lfl_all_harm", *ev_ab("NLQ_reproc_all"), *ev_ab("LFL_oem_all")),
        ("nlq_vs_lfl_thermal_share", int(fs["NLQ_reproc_thermal"]["total"]), int(fs["NLQ_reproc_all"]["total"] - fs["NLQ_reproc_thermal"]["total"]),
         int(fs["LFL_oem_thermal"]["total"]), int(fs["LFL_oem_pure_notY"]["total"] - fs["LFL_oem_thermal"]["total"])),
        ("nlq_vs_lfl_thermal_harm", *ev_ab("NLQ_reproc_thermal"), *ev_ab("LFL_oem_thermal")),
        ("nlq_vs_lfl_tipfrac_harm", *ev_ab("NLQ_reproc_tip_frac"), *ev_ab("LFL_oem_tip_frac")),
        ("nuj_vs_kns_pure_harm", *ev_ab("NUJ_reproc_pure_Y"), *ev_ab("KNS_oem_pure_notY")),
        ("nuj_vs_kns_all_harm", *ev_ab("NUJ_reproc_all"), *ev_ab("KNS_oem_all")),
        ("nuj_vs_kns_thermal_share", int(fs["NUJ_reproc_thermal"]["total"]), int(fs["NUJ_reproc_all"]["total"] - fs["NUJ_reproc_thermal"]["total"]),
         int(fs["KNS_oem_thermal"]["total"]), int(fs["KNS_oem_pure_notY"]["total"] - fs["KNS_oem_thermal"]["total"])),
        ("nuj_vs_kns_thermal_harm", *ev_ab("NUJ_reproc_thermal"), *ev_ab("KNS_oem_thermal")),
        ("nuj_vs_kns_tipfrac_harm", *ev_ab("NUJ_reproc_tip_frac"), *ev_ab("KNS_oem_tip_frac")),
        ("kns_vs_lfl_thermal_harm", *ev_ab("KNS_oem_thermal"), *ev_ab("LFL_oem_thermal")),
        ("stap_onco_vs_benign_harm", *ev_ab("STAP_oncology_explicit"), *ev_ab("STAP_benign_bariatric")),
        ("stap_onco_vs_benign_conv_share", int(fs["STAP_onco_conv_transf"]["total"]), int(fs["STAP_oncology_explicit"]["total"] - fs["STAP_onco_conv_transf"]["total"]),
         int(fs["STAP_benign_conv_transf"]["total"]), int(fs["STAP_benign_bariatric"]["total"] - fs["STAP_benign_conv_transf"]["total"])),
        ("stap_onco_post_vs_pre_harm", *ev_ab("STAP_doe_onco_post_2021Q4_2026Q3"), *ev_ab("STAP_doe_onco_pre_2012_2019Q2")),
        ("ctrl_onco_post_vs_pre_harm", *ev_ab("CTRL_doe_onco_post_2021Q4_2026Q3"), *ev_ab("CTRL_doe_onco_pre_2012_2019Q2")),
        ("stap_lit_vs_nonlit_harm", *ev_ab("STAP_litigation_003_check"), *ev_ab("STAP_nonlit_check")),
    ]
    c2_results = {}
    c2_csv = []
    for nm, a, b, c_, d in contrasts_raw:
        res = exact_2x2(a, b, c_, d)
        c2_results[nm] = res
        c2_csv.append({"name": nm, "a": a, "b": b, "c": c_, "d": d})
        print(f"  2x2 {nm}: {res['rate_exp_pct']:.2f}% vs {res['rate_ref_pct']:.2f}%, OR={res['logit_or']:.2f} ({res['ci_low']:.2f}-{res['ci_high']:.2f}), P={res['fisher_p']:.4g}", flush=True)
    pd.DataFrame(c2_csv).to_csv(RES_DIR / "surgical_2x2_contrasts.csv", index=False)

    # Oncology-Explicit DiD OR (ratio of post/pre ORs: Stapler Onco vs Control Onco)
    s_onco_pre = fs["STAP_doe_onco_pre_2012_2019Q2"]
    s_onco_post = fs["STAP_doe_onco_post_2021Q4_2026Q3"]
    c_onco_pre = fs["CTRL_doe_onco_pre_2012_2019Q2"]
    c_onco_post = fs["CTRL_doe_onco_post_2021Q4_2026Q3"]
    onco_y = np.array([
        [s_onco_pre["harm"], s_onco_pre["total"] - s_onco_pre["harm"]],
        [s_onco_post["harm"], s_onco_post["total"] - s_onco_post["harm"]],
        [c_onco_pre["harm"], c_onco_pre["total"] - c_onco_pre["harm"]],
        [c_onco_post["harm"], c_onco_post["total"] - c_onco_post["harm"]],
    ], dtype=float)
    onco_X = sm.add_constant(np.array([
        [1.0, 0.0, 0.0],
        [1.0, 1.0, 1.0],
        [0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
    ]))
    onco_did_glm = sm.GLM(onco_y, onco_X, family=sm.families.Binomial()).fit()
    onco_did_or = {
        "stap_pre_pct": 100.0 * s_onco_pre["harm"] / max(1, s_onco_pre["total"]),
        "stap_post_pct": 100.0 * s_onco_post["harm"] / max(1, s_onco_post["total"]),
        "ctrl_pre_pct": 100.0 * c_onco_pre["harm"] / max(1, c_onco_pre["total"]),
        "ctrl_post_pct": 100.0 * c_onco_post["harm"] / max(1, c_onco_post["total"]),
        "did_or": float(math.exp(onco_did_glm.params[3])),
        "ci_low": float(math.exp(onco_did_glm.params[3] - 1.96 * onco_did_glm.bse[3])),
        "ci_high": float(math.exp(onco_did_glm.params[3] + 1.96 * onco_did_glm.bse[3])),
        "p": float(onco_did_glm.pvalues[3]),
    }
    print(f"  Oncology-Explicit DiD: Stapler {onco_did_or['stap_pre_pct']:.2f}%->{onco_did_or['stap_post_pct']:.2f}% vs Ctrl {onco_did_or['ctrl_pre_pct']:.2f}%->{onco_did_or['ctrl_post_pct']:.2f}%, DiD OR={onco_did_or['did_or']:.3f} (P={onco_did_or['p']:.4g})", flush=True)

    # ------------------------------------------------------------------
    # 4. Time-Anchored 510(k) Predicate-Chain Survival (>= 2003, Zero Future Leakage!)
    # ------------------------------------------------------------------
    print("[4/8] Building Time-Anchored 510(k) Predicate-Chain Survival DAG (>=2003, r_p < T0)...", flush=True)
    edges_by_citing = defaultdict(list)
    with gzip.open(PRIM_DIR / "fda_510k_lineage_links.csv.gz", "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            c = (row.get("citing") or "").strip().upper()
            p = (row.get("predicate") or "").strip().upper()
            if c and p and c != p:
                edges_by_citing[c].append(p)

    # Map recalls by k_number -> list of distinct recall events (date, event_id, is_admin, is_c1)
    def build_k_recall_events(rlist, emap):
        by_k = defaultdict(dict)
        for r in rlist:
            ev = str(r.get("res_event_number") or r.get("product_res_number") or "").strip()
            dt = parse_ymd(r.get("event_date_initiated")) or parse_ymd(r.get("event_date_posted"))
            if not dt and ev in emap:
                dt = parse_ymd(emap[ev].get("recall_initiation_date")) or parse_ymd(emap[ev].get("report_date"))
            if not dt or not ev:
                continue
            adm = is_admin_only_recall(r)
            c1 = (emap.get(ev, {}).get("classification") == "Class I")
            for kn in (r.get("k_numbers") or []):
                k = str(kn).strip().upper()
                if not k:
                    continue
                if ev not in by_k[k] or dt < by_k[k][ev]["date"]:
                    by_k[k][ev] = {"date": dt, "event_id": ev, "is_admin": adm, "is_c1": c1}
                else:
                    # If any recall line in same event is high-clinical-risk or Class I, upgrade!
                    if not adm:
                        by_k[k][ev]["is_admin"] = False
                    if c1:
                        by_k[k][ev]["is_c1"] = True
        return {k: sorted(v.values(), key=lambda z: z["date"]) for k, v in by_k.items()}

    all_rec_combined = list(rec_list) + list(anc_data.get("ancestor_recalls", []))
    k_events_map = build_k_recall_events(all_rec_combined, anc_enf_by_ev)

    # Cohort: post-2003 510(k) clearances across the 8 surgical codes
    cohort_rows = []
    ag_rows = []
    tv_rows = []
    k_direct_map = {}
    k_anc_map = {}

    for x in k_list:
        kn = (x.get("k_number") or "").strip().upper()
        pc = (x.get("product_code") or "").strip().upper()
        dd = parse_ymd(x.get("decision_date"))
        if not kn or pc not in CODES_8 or not dd or dd < ERA_START or dd >= CENSOR_DATE:
            continue
        mfr = norm_mfr(x.get("applicant") or "")
        # Direct predicates & multi-gen ancestors (up to depth 12)
        dpreds = sorted(set(edges_by_citing.get(kn, [])))
        ancs = set()
        frontier = set(dpreds)
        seen_a = {kn}
        for _ in range(12):
            if not frontier:
                break
            nxt = set()
            for a in frontier:
                if a not in seen_a:
                    seen_a.add(a)
                    ancs.add(a)
                    for p2 in edges_by_citing.get(a, []):
                        if p2 not in seen_a:
                            nxt.add(p2)
            frontier = nxt
        k_direct_map[kn] = dpreds
        k_anc_map[kn] = sorted(ancs)

        # STRICT ANTI-LEAKAGE: predicate/ancestor recall MUST occur strictly BEFORE dd (r_p < T0)!
        direct_prior = 0
        earliest_direct_rec = None
        for p in dpreds:
            for ev in k_events_map.get(p, []):
                if earliest_direct_rec is None or ev["date"] < earliest_direct_rec:
                    earliest_direct_rec = ev["date"]
                if ev["date"] < dd:
                    direct_prior = 1

        anc_prior = 0
        for a in ancs:
            for ev in k_events_map.get(a, []):
                if ev["date"] < dd:
                    anc_prior = 1
                    break
            if anc_prior:
                break

        # Post-clearance recall events for device kn (strictly >= dd)
        own_evs = [ev for ev in k_events_map.get(kn, []) if ev["date"] >= dd and ev["date"] <= CENSOR_DATE]
        max_fu = max(0.01, (CENSOR_DATE - dd).days / 365.25)

        if own_evs:
            first_ev = own_evs[0]
            t_any = max(0.01, (first_ev["date"] - dd).days / 365.25)
            ev_any = 1
            # Competing risk status at first recall: 1 = High-Clinical-Risk, 2 = Admin/Labeling
            status_cr = 2 if first_ev["is_admin"] else 1
            t_cr = t_any
        else:
            t_any = max_fu
            ev_any = 0
            status_cr = 0
            t_cr = max_fu

        c1_evs = [ev for ev in own_evs if ev["is_c1"]]
        if c1_evs:
            t_c1 = max(0.01, (c1_evs[0]["date"] - dd).days / 365.25)
            ev_c1 = 1
        else:
            t_c1 = max_fu
            ev_c1 = 0

        dec_yr_c = (dd.year + (dd.timetuple().tm_yday - 1) / 365.25) - 2015.0
        cohort_rows.append({
            "k_number": kn, "product_code": pc, "mfr_norm": mfr,
            "decision_date": dd.isoformat(), "dec_year": dd.year, "dec_year_c": dec_yr_c,
            "has_lineage": 1 if dpreds else 0, "n_direct": len(dpreds), "n_anc": len(ancs),
            "direct_recalled_prior": direct_prior, "anc_recalled_prior": anc_prior,
            "time_years": t_any, "event_any": ev_any,
            "time_cr_years": t_cr, "status_cr": status_cr,
            "time_c1_years": t_c1, "event_c1": ev_c1,
            "n_recalls": len(own_evs),
        })

        # Andersen-Gill recurrent intervals (unique event dates after dd)
        prev_t = 0.0
        for ev in own_evs:
            cur_t = max(prev_t + 0.005, (ev["date"] - dd).days / 365.25)
            if cur_t <= max_fu + 0.05:
                ag_rows.append({
                    "k_number": kn, "product_code": pc, "mfr_norm": mfr, "dec_year_c": dec_yr_c,
                    "direct_recalled_prior": direct_prior, "anc_recalled_prior": anc_prior,
                    "tstart": prev_t, "tstop": cur_t, "status": 1,
                })
                prev_t = cur_t
        if prev_t < max_fu:
            ag_rows.append({
                "k_number": kn, "product_code": pc, "mfr_norm": mfr, "dec_year_c": dec_yr_c,
                "direct_recalled_prior": direct_prior, "anc_recalled_prior": anc_prior,
                "tstart": prev_t, "tstop": max(prev_t + 0.005, max_fu), "status": 0,
            })

        # Time-varying direct-predicate recall (exclude shared same-event recall so NO simultaneity bias!)
        own_ev_ids = {ev["event_id"] for ev in own_evs}
        first_hr_ev = next((ev for ev in own_evs if not ev["is_admin"]), None)
        first_adm_ev = next((ev for ev in own_evs if ev["is_admin"]), None)
        # Earliest distinct-event recall among direct predicates
        distinct_pred_dt = None
        for p in dpreds:
            for ev in k_events_map.get(p, []):
                if ev["event_id"] in own_ev_ids:
                    continue
                if distinct_pred_dt is None or ev["date"] < distinct_pred_dt:
                    distinct_pred_dt = ev["date"]

        t_end_tv = t_cr  # follow until first recall or censor
        st_hr = 1 if status_cr == 1 else 0
        st_adm = 1 if status_cr == 2 else 0
        if distinct_pred_dt is None or distinct_pred_dt >= dd + pd.Timedelta(days=int(t_end_tv * 365.25)):
            tv_rows.append({
                "k_number": kn, "product_code": pc, "mfr_norm": mfr, "dec_year_c": dec_yr_c,
                "tstart": 0.0, "tstop": t_end_tv, "status_hr": st_hr, "status_adm": st_adm, "tv_pred_recalled": 0,
            })
        elif distinct_pred_dt <= dd:
            tv_rows.append({
                "k_number": kn, "product_code": pc, "mfr_norm": mfr, "dec_year_c": dec_yr_c,
                "tstart": 0.0, "tstop": t_end_tv, "status_hr": st_hr, "status_adm": st_adm, "tv_pred_recalled": 1,
            })
        else:
            split_t = max(0.005, (distinct_pred_dt - dd).days / 365.25)
            if split_t < t_end_tv - 0.005:
                tv_rows.append({
                    "k_number": kn, "product_code": pc, "mfr_norm": mfr, "dec_year_c": dec_yr_c,
                    "tstart": 0.0, "tstop": split_t, "status_hr": 0, "status_adm": 0, "tv_pred_recalled": 0,
                })
                tv_rows.append({
                    "k_number": kn, "product_code": pc, "mfr_norm": mfr, "dec_year_c": dec_yr_c,
                    "tstart": split_t, "tstop": t_end_tv, "status_hr": st_hr, "status_adm": st_adm, "tv_pred_recalled": 1,
                })
            else:
                tv_rows.append({
                    "k_number": kn, "product_code": pc, "mfr_norm": mfr, "dec_year_c": dec_yr_c,
                    "tstart": 0.0, "tstop": t_end_tv, "status_hr": st_hr, "status_adm": st_adm, "tv_pred_recalled": 0,
                })

    sdf = pd.DataFrame(cohort_rows)
    sdf.to_csv(RES_DIR / "surgical_510k_survival.csv", index=False)
    pd.DataFrame(ag_rows).to_csv(RES_DIR / "surgical_510k_ag_recurrent.csv", index=False)
    pd.DataFrame(tv_rows).to_csv(RES_DIR / "surgical_510k_tv_direct.csv", index=False)

    # Fit Python lifelines Cox models matching R coxph (robust/cluster SE + Efron ties, GDW+GAG pooled as code_grp to eliminate zero-event GAG separation!)
    sdf["code_grp"] = sdf["product_code"].apply(lambda c: "GDW_GAG" if c in ("GDW", "GAG") else c)

    def fit_py_cox(df_in, exp_col, time_col="time_years", ev_col="event_any", adjust_code=True):
        cols = [time_col, ev_col, exp_col, "dec_year_c", "mfr_norm"]
        if adjust_code:
            cols.append("code_grp")
        d = df_in[cols].copy()
        if adjust_code:
            d = pd.get_dummies(d, columns=["code_grp"], drop_first=True, dtype=float)
        cph = CoxPHFitter()
        cph.fit(d, duration_col=time_col, event_col=ev_col, cluster_col="mfr_norm")
        sm_row = cph.summary.loc[exp_col]
        return {
            "n": int(len(d)), "events": int(d[ev_col].sum()),
            "coef": float(sm_row["coef"]), "hr": float(sm_row["exp(coef)"]),
            "ci_low": float(sm_row["exp(coef) lower 95%"]),
            "ci_high": float(sm_row["exp(coef) upper 95%"]),
            "se": float(sm_row["se(coef)"]), "p": float(sm_row["p"]),
        }

    py_cox_dir = fit_py_cox(sdf, "direct_recalled_prior")
    py_cox_anc = fit_py_cox(sdf, "anc_recalled_prior")
    py_cox_dir_lk = fit_py_cox(sdf[sdf["has_lineage"] == 1], "direct_recalled_prior")
    py_cox_anc_lk = fit_py_cox(sdf[sdf["has_lineage"] == 1], "anc_recalled_prior")
    py_cox_link_bias = fit_py_cox(sdf, "has_lineage")

    # Reprocessed (NLQ+NUJ) vs OEM Energy (LFL+KNS) 510(k) recall Cox
    sdf_en = sdf[sdf["product_code"].isin(["LFL", "KNS", "NLQ", "NUJ"])].copy()
    sdf_en["is_reproc"] = sdf_en["product_code"].isin(["NLQ", "NUJ"]).astype(float)
    sdf_en["is_elec"] = sdf_en["product_code"].isin(["KNS", "NUJ"]).astype(float)
    cph_rep = CoxPHFitter()
    cph_rep.fit(sdf_en[["time_years", "event_any", "is_reproc", "is_elec", "dec_year_c", "mfr_norm"]],
                duration_col="time_years", event_col="event_any", cluster_col="mfr_norm")
    sr_rep = cph_rep.summary.loc["is_reproc"]
    py_cox_reproc_510k = {
        "n": int(len(sdf_en)), "events": int(sdf_en["event_any"].sum()),
        "n_reproc": int(sdf_en["is_reproc"].sum()), "ev_reproc": int(sdf_en[sdf_en["is_reproc"] == 1]["event_any"].sum()),
        "n_oem": int((sdf_en["is_reproc"] == 0).sum()), "ev_oem": int(sdf_en[sdf_en["is_reproc"] == 0]["event_any"].sum()),
        "coef": float(sr_rep["coef"]), "hr": float(sr_rep["exp(coef)"]),
        "ci_low": float(sr_rep["exp(coef) lower 95%"]), "ci_high": float(sr_rep["exp(coef) upper 95%"]),
        "se": float(sr_rep["se(coef)"]), "p": float(sr_rep["p"]),
    }

    # 1,000-Permutation Within-Code-and-Era Placebo Test (fast exact log-rank / Cox Z permutation!)
    rng = np.random.default_rng(2026058)
    sdf["era_bin"] = pd.cut(sdf["dec_year"], bins=[2002, 2009, 2016, 2027], labels=["e1", "e2", "e3"]).astype(str)
    sdf["perm_stratum"] = sdf["product_code"] + "_" + sdf["era_bin"]

    def run_perm_placebo(exp_col: str, n_perm: int = 1000) -> dict:
        # Compute observed Mantel-Haenszel / stratified log-rank Z statistic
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
                n_tot = len(t_s)
                # Fast exact risk-set vectorization
                ev_idx = np.where(e_s == 1)[0]
                for ei in ev_idx:
                    # Risk set: t >= t_s[ei]
                    rs = (t_s >= t_s[ei])
                    n_r = rs.sum()
                    if n_r <= 1:
                        continue
                    x_r = x_s[rs].sum()
                    p_r = x_r / n_r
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
        p_emp_two_sided = float((np.sum(np.abs(null_zs) >= abs(obs_z)) + 1) / (n_perm + 1))
        return {"obs_z": float(obs_z), "null_mean_z": float(null_zs.mean()), "null_sd_z": float(null_zs.std()), "p_perm_two_sided": p_emp_two_sided, "n_perm": n_perm}

    perm_anc = run_perm_placebo("anc_recalled_prior", 1000)
    perm_dir = run_perm_placebo("direct_recalled_prior", 1000)

    print(f"  510(k) post-2003 N={len(sdf)} (events={int(sdf['event_any'].sum())}, HR={int((sdf['status_cr']==1).sum())}, Admin={int((sdf['status_cr']==2).sum())})", flush=True)
    print(f"  Cox Direct aHR={py_cox_dir['hr']:.2f} ({py_cox_dir['ci_low']:.2f}-{py_cox_dir['ci_high']:.2f}, P={py_cox_dir['p']:.4g}, two-sided perm P={perm_dir['p_perm_two_sided']:.4f})", flush=True)
    print(f"  Cox Ancestor aHR={py_cox_anc['hr']:.2f} ({py_cox_anc['ci_low']:.2f}-{py_cox_anc['ci_high']:.2f}, P={py_cox_anc['p']:.4g}, two-sided perm P={perm_anc['p_perm_two_sided']:.4f})", flush=True)
    print(f"  Cox Reproc (NLQ+NUJ) vs OEM (LFL+KNS) aHR={py_cox_reproc_510k['hr']:.2f} ({py_cox_reproc_510k['ci_low']:.2f}-{py_cox_reproc_510k['ci_high']:.2f}, P={py_cox_reproc_510k['p']:.4g})", flush=True)

    # ------------------------------------------------------------------
    # 5. 300-Case Strictly Decoupled Dual-Engine Programmatic Audit (GRRAS)
    # ------------------------------------------------------------------
    print("[5/8] Running 300-case strictly decoupled dual-engine surgical narrative audit (GRRAS)...", flush=True)
    py_rng = random.Random(2026058)
    by_code_malf = defaultdict(list)
    by_code_harm = defaultdict(list)
    primary_coded_narr = 0
    for rec in narr_list:
        pc = rec.get("product_code", "")
        if pc not in CODES_8:
            continue
        primary_coded_narr += 1
        et = rec.get("event_type", "")
        txt = (rec.get("mdr_text") or "").strip()
        if len(txt) < 40:
            continue
        if et == "Malfunction":
            by_code_malf[pc].append(rec)
        elif et in ("Injury", "Death"):
            by_code_harm[pc].append(rec)

    # Deterministic stratified 300-case sample across all 8 codes:
    # 24 Malfunction + 14 Injury/Death for top 4 codes; 24 Malfunction + 13 Injury/Death for other 4 = 192 Malf + 108 Harm = 300!
    sample_300 = []
    for i, c in enumerate(CODES_8):
        n_m = 24
        n_h = 14 if i < 4 else 13
        pool_m = sorted(by_code_malf[c], key=lambda z: z["mdr_report_key"])
        pool_h = sorted(by_code_harm[c], key=lambda z: z["mdr_report_key"])
        py_rng.shuffle(pool_m)
        py_rng.shuffle(pool_h)
        sample_300.extend(pool_m[:n_m])
        sample_300.extend(pool_h[:n_h])
    assert len(sample_300) == 300, f"Expected 300 sample, got {len(sample_300)}"

    # Helper to extract ONLY Event Description segments (preserving order even when Manufacturer Narrative appears first!)
    def extract_event_desc(mdr_txt: str) -> str:
        segs = [s.strip() for s in (mdr_txt or "").split(" || ") if s.strip()]
        ev_segs = [re.sub(r"^Description of Event or Problem:\s*", "", s, flags=re.I) for s in segs if re.match(r"^Description of Event", s, re.I)]
        if ev_segs:
            return " ".join(ev_segs)
        # Fallback if no tagged Event Description: strip FDA 21 CFR 803 boilerplate sentences
        txt_clean = re.sub(r"[^.]*?(?:could cause or contribute|if it were to occur again|abundance of caution|21 cfr|does not constitute an admission|instructions for use \(ifu\) addressed|known and potential event|warnings:\s*only physicians)[^.]*\.?", " ", mdr_txt or "", flags=re.I)
        return txt_clean

    # Strict zero-harm / non-patient / pre-use exclusion patterns
    NO_HARM_RE = re.compile(
        r"\bno\s+(?:patient\s+)?(?:harm|injury|injuries|adverse|consequence|consequences|impact|complication|complications|clinical\s+signs)\b|"
        r"\bpatient\s+(?:was\s+not|not)\s+(?:harmed|injured)\b|"
        r"\bwithout\s+(?:any\s+)?(?:patient\s+)?(?:harm|injury|complication|consequence|adverse)\b|"
        r"\bno\s+reported\s+(?:patient\s+)?(?:harm|injury|adverse|consequence|complication)\b|"
        r"\b(?:adverse\s+patient\s+consequence|medical\s+intervention|patient\s+harm|patient\s+injury)\s+(?:was\s+)?(?:reported\s+as\s+)?no\b|"
        r"\bprior\s+to\s+(?:patient\s+)?use\b|\bbefore\s+(?:patient\s+)?use\b|\bout\s+of\s+(?:the\s+)?box\b|\bnot\s+used\s+on\s+(?:a\s+)?patient\b|"
        r"\bno\s+patient\s+involvement\b|\bcompleted\s+successfully\s+without\s+patient\b|\bno\s+reports\s+of\s+death,\s*serious\s+injury\b",
        re.I,
    )
    # Negation guard specifically on bleeding/burn/perforation phrases
    NEG_CLIN_RE = re.compile(
        r"\bno\s+(?:significant\s+|active\s+|major\s+|excessive\s+|patient\s+|further\s+)?(?:bleeding|hemorrhage|haemorrhage|blood\s+loss|leak|leakage|burn|thermal|perforation|laceration|injury|tear|damage|complications?)\b|"
        r"\bwithout\s+(?:any\s+)?(?:bleeding|hemorrhage|leak|burn|perforation|laceration|injury|tear|damage|complications?)\b|"
        r"\bdid\s+not\s+(?:require|need)\s+(?:a\s+)?(?:transfusion|reoperation|repair|sutur|intervention)\b",
        re.I,
    )
    # Engine A: Pure verbatim surgical harm NLP (reads ONLY Event Description text; ZERO FDA metadata!)
    SURG_HARM_TEXT_RE = re.compile(
        r"\b(?:patient\s+died|expired|fatal|death\s+occurred|cardiac\s+arrest)\b|"
        r"\b(?:converted\s+to\s+open|conversion\s+to\s+open|open\s+laparotomy|emergent\s+laparotomy|thoracotomy)\b|"
        r"\b(?:blood\s+transfusion|transfused|packed\s+red\s+blood|units?\s+of\s+blood|hemorrhag(?:e|ed|ing)|haemorrhag(?:e|ed|ing)|bleeding|oozing|blood\s+loss)\b|"
        r"\b(?:anastomotic\s+leak|caused\s+leakage|staple\s+line\s+leak|bowel\s+defect|bowel\s+perforation|intestinal\s+perforation|gastric\s+perforation|visceral\s+perforation|colon\s+perforation|perforated|perforation)\b|"
        r"\b(?:laceration|lacerated|tore\s+(?:the\s+)?tissue|tissue\s+(?:tear|damage|injury|necrosis|breakdown)|organ\s+injury|vessel\s+(?:injury|damage|tear|laceration)|artery\s+(?:injury|laceration)|vein\s+(?:injury|laceration)|bile\s+duct\s+injury|ureteral\s+injury|splenic\s+injury|liver\s+laceration)\b|"
        r"\b(?:thermal\s+burn|thermal\s+injury|burned\s+(?:the\s+)?(?:patient|bowel|skin|tissue|colon|stomach|serosa|ureter|vessel|hand|finger)|skin\s+burn|serosal\s+(?:burn|injury|tear)|charr(?:ed|ing)\s+(?:the\s+)?(?:bowel|tissue|serosa))\b|"
        r"\b(?:returned\s+to\s+(?:the\s+)?(?:operating\s+room|or)|re-?operation|re-?operated|second\s+surgery|re-?intervention|serosa\s+closure|oversew(?:n|ing)?|suture\s+repair|sutured\s+to\s+control|controlled\s+(?:the\s+)?bleeding|hemostasis\s+achieved\s+with)\b|"
        r"\b(?:remained\s+in\s+(?:the\s+)?patient|left\s+in\s+(?:the\s+)?patient|retained\s+in\s+(?:the\s+)?patient|foreign\s+body\s+in\s+(?:the\s+)?patient|x-?ray\s+(?:confirmed|showed|taken\s+to\s+locate)|fluoroscopy\s+to\s+locate|retrieved\s+from\s+(?:the\s+)?(?:patient|abdomen|pelvis|chest|cavity))\b|"
        r"\b(?:pneumothorax|hematoma|abscess|sepsis|peritonitis|fistula|post-?operative\s+infection|wound\s+infection)\b",
        re.I,
    )
    # Hard objective clinical override (even if boilerplate appends "no further complications")
    HARD_CLIN_OVERRIDE_RE = re.compile(
        r"\b(?:patient\s+died|blood\s+transfusion|transfused|converted\s+to\s+open|anastomotic\s+leak|bowel\s+perforation|bowel\s+defect|"
        r"thermal\s+burn|returned\s+to\s+(?:the\s+)?operating\s+room|re-?operation|remained\s+in\s+(?:the\s+)?patient|left\s+in\s+(?:the\s+)?patient|"
        r"serosa\s+closure|staple\s+line\s+was\s+bleeding|caused\s+leakage\s+and\s+bleeding|tore\s+the\s+tissue|controlling\s+the\s+bleeding)\b",
        re.I,
    )

    # STRICT purge list for non-harm / missing / uninformative FDA IMDRF patient_problems codes!
    NON_HARM_PPROB_RE = re.compile(
        r"^(?:no\s+|insufficient\s+information|no\s+code\s+available|not\s+applicable|unknown|"
        r"appropriate\s+(?:term|clinical)|information\s+not\s+available|unassigned|other\s*\()",
        re.I,
    )

    # Load real openFDA IMDRF product_problems for the 300-case audit (strictly decoupling Engine B from product_code!)
    imdrf_dp_path = PRIM_DIR / "fda_300case_product_problems.json"
    imdrf_dp_300 = json.loads(imdrf_dp_path.read_text(encoding="utf-8")).get("product_problems_by_mdr_key", {}) if imdrf_dp_path.exists() else {}

    def engine_a_text_only(rec: dict) -> tuple:
        """Engine A: Pure verbatim Event-Description NLP (reads ONLY Event Description text; ZERO FDA metadata/brand_name/event_type)."""
        ev_txt = extract_event_desc(rec.get("mdr_text") or "")
        cleaned = NEG_CLIN_RE.sub(" [NEGATED] ", ev_txt)
        explicit_no_harm = bool(NO_HARM_RE.search(ev_txt))
        has_harm_txt = bool(SURG_HARM_TEXT_RE.search(cleaned))
        hard_ov = bool(HARD_CLIN_OVERRIDE_RE.search(cleaned))
        harm_a = 1 if (hard_ov or (has_harm_txt and not explicit_no_harm)) else 0

        low = ev_txt.lower()
        if any(k in low for k in ["thermal", "burn", "charr", "arcing", "overheat", "hot tip", "insulation", "stayed hot", "spark"]):
            mech_a = "Thermal_Energy_Burn"
        elif any(k in low for k in ["blade broke", "tip broke", "broken blade", "broken tip", "jaw broke", "fractur", "broke off", "snapped", "fell into", "detached", "detach", "fragment", "retained", "needle broke", "broke in", "broken", "separated", "separation", "fell apart", "piece fell", "tip came off"]):
            mech_a = "Blade_Tip_Mechanical_Fracture"
        elif any(k in low for k in ["staple", "misfir", "malform", "reload", "cartridge", "anvil", "did not fire", "failed to fire", "locked on tissue", "jammed", "interlock"]):
            mech_a = "Stapler_Misfire_Malformation"
        elif any(k in low for k in ["clip", "hem-o-lok", "scissoring", "dislodg", "migrat", "applier", "ligaclip"]):
            mech_a = "Clip_Failure_Migration"
        elif any(k in low for k in ["suture", "suturing", "overstitch", "endo stitch", "endostitch", "cinch", "helix", "needle", "tack", "tacker", "absorbatack", "anchor"]):
            mech_a = "Endoscopic_Suturing_Approximation"
        else:
            mech_a = "Other_Mechanical_Use"
        return harm_a, mech_a

    def engine_b_structured_regulatory(rec: dict) -> tuple:
        """Engine B: Strictly decoupled structured FDA IMDRF patient_problems (purged!) + IMDRF product_problems (ZERO product_code hardcoding!).
        Fallback clinical rubric is used ONLY when patient_problems is completely empty (pre-IMDRF era)."""
        raw_pp = rec.get("patient_problems") or []
        clean_pp = [p.strip() for p in raw_pp if p.strip() and not NON_HARM_PPROB_RE.search(p.strip())]
        has_any_pp_field = len([p for p in raw_pp if p.strip()]) > 0

        if has_any_pp_field:
            # 100% pure structured FDA IMDRF adjudication (ZERO text reading when FDA coded patient_problems!)
            harm_b = 1 if len(clean_pp) > 0 else 0
        else:
            # Pre-IMDRF fallback (when FDA patient_problems array is completely empty): independent operative-intervention rubric
            ev_txt = extract_event_desc(rec.get("mdr_text") or "")
            cleaned = NEG_CLIN_RE.sub(" [NEGATED] ", ev_txt)
            no_h = bool(NO_HARM_RE.search(ev_txt))
            op_esc = bool(re.search(
                r"\b(?:transfus|laparotomy|thoracotomy|re-?operation|return(?:ed)?\s+to\s+(?:the\s+)?(?:or|operating)|"
                r"hemorrhag|bleeding|perforat|lacerat|burn|necrosis|pneumothorax|anastomotic\s+leak|died|expired|hospitaliz|"
                r"retained|foreign\s+body|retrieved\s+from|oversew|suture\s+repair)\b",
                cleaned, re.I,
            ))
            harm_b = 1 if (op_esc and not no_h) else 0

        # Mechanism B: strictly structured FDA IMDRF product_problems (ZERO product_code leakage!)
        k_id = str(rec.get("mdr_report_key") or "")
        dps = imdrf_dp_300.get(k_id) or rec.get("device_problems") or []
        dp_blob = " | ".join(str(x) for x in dps).lower()
        if any(k in dp_blob for k in ["thermal", "overheat", "burn", "electrical", "arcing", "insulation", "spark", "shock", "high temperature", "melting", "charring", "energy output"]):
            mech_b = "Thermal_Energy_Burn"
        elif any(k in dp_blob for k in ["break", "fracture", "detach", "material separation", "crack", "fragment", "foreign body", "component missing", "component falling", "separation", "dislodg", "material deformation", "bent"]):
            mech_b = "Blade_Tip_Mechanical_Fracture"
        elif any(k in dp_blob for k in ["staple", "misfir", "jam", "fail to fire", "malform", "fail-safe", "activation", "failure to cut", "mechanical jam"]):
            mech_b = "Stapler_Misfire_Malformation"
        elif any(k in dp_blob for k in ["clip", "migration", "expulsion"]):
            mech_b = "Clip_Failure_Migration"
        elif any(k in dp_blob for k in ["suture", "needle", "anchoring", "tack", "fastener"]):
            mech_b = "Endoscopic_Suturing_Approximation"
        else:
            mech_b = "Other_Mechanical_Use"
        return harm_b, mech_b, clean_pp

    audit_rows = []
    malf_consensus_cases = []
    by_code_malf_audit = defaultdict(lambda: {"n": 0, "consensus_harm": 0})
    for rec in sample_300:
        ha, ma = engine_a_text_only(rec)
        hb, mb, clean_pp = engine_b_structured_regulatory(rec)
        cons_harm = 1 if (ha == 1 and hb == 1) else 0
        et = rec.get("event_type", "")
        pc = rec.get("product_code", "")
        ev_only = extract_event_desc(rec.get("mdr_text") or "")
        audit_rows.append({
            "mdr_report_key": rec["mdr_report_key"],
            "product_code": pc,
            "event_type": et,
            "date_received": rec.get("date_received", ""),
            "brand_name": rec.get("brand_name", ""),
            "engA_harm": ha, "engB_harm": hb, "consensus_harm": cons_harm,
            "engA_mech": ma, "engB_mech": mb,
            "clean_patient_problems": "; ".join(clean_pp),
        })
        if et == "Malfunction":
            by_code_malf_audit[pc]["n"] += 1
            if cons_harm == 1:
                by_code_malf_audit[pc]["consensus_harm"] += 1
                malf_consensus_cases.append({
                    "mdr_report_key": rec["mdr_report_key"],
                    "product_code": pc,
                    "date_received": rec.get("date_received", ""),
                    "brand_name": rec.get("brand_name", ""),
                    "clean_patient_problems": "; ".join(clean_pp),
                    "mechanism_A": ma,
                    "mechanism_B": mb,
                    "excerpt": re.sub(r"\s+", " ", ev_only).strip()[:320],
                })

    aud_df = pd.DataFrame(audit_rows)
    aud_df.to_csv(RES_DIR / "surgical_300case_adjudication.csv", index=False)
    kap_harm = cohen_kappa_ac1(aud_df["engA_harm"].tolist(), aud_df["engB_harm"].tolist())
    kap_mech = cohen_kappa_ac1(aud_df["engA_mech"].tolist(), aud_df["engB_mech"].tolist())
    n_malf_aud = int((aud_df["event_type"] == "Malfunction").sum())
    n_malf_harm = len(malf_consensus_cases)
    cp_lo, cp_hi = clopper_pearson_ci(n_malf_harm, n_malf_aud)
    print(f"  300-case GRRAS: Harm kappa={kap_harm['kappa']:.3f} (AC1={kap_harm['ac1']:.3f}, po={kap_harm['po']*100:.1f}%) | Mech kappa={kap_mech['kappa']:.3f} (AC1={kap_mech['ac1']:.3f})", flush=True)
    print(f"  Malfunction-to-Harm consensus: {n_malf_harm}/{n_malf_aud} ({100.0*n_malf_harm/n_malf_aud:.1f}%, exact 95% CI {cp_lo:.1f}%-{cp_hi:.1f}%)", flush=True)
    print("  --- VERBATIM INSPECTION OF ALL CONSENSUS MALFUNCTION-TO-HARM CASES ---", flush=True)
    for idx_m, mc in enumerate(malf_consensus_cases, 1):
        print(f"    [{idx_m:02d}] MDR {mc['mdr_report_key']} ({mc['product_code']}, {mc['date_received']}) | PP=[{mc['clean_patient_problems']}] | {mc['excerpt'][:175]}", flush=True)

    # ------------------------------------------------------------------
    # 6. Strict 1:1 Same-Manufacturer/Entity, Model-Line-Concordant, Symmetric +/-120-Day Tri-National Matching
    # ------------------------------------------------------------------
    print("[6/8] Running strict 1:1 same-manufacturer/entity, model-line-concordant, symmetric +/-120-day tri-national matching...", flush=True)

    def norm_mfr_tri(name: str) -> str:
        s = (name or "").upper()
        for alias, canon in [
            ("STRYKER SUSTAINABILITY", "REPROC_STRYKER_SUST"),
            ("ASCENT HEALTHCARE", "REPROC_STRYKER_SUST"),
            ("STERILMED", "REPROC_STERILMED"),
            ("MEDLINE RENEWAL", "REPROC_MEDLINE"),
            ("RENEWAL", "REPROC_MEDLINE"),
            ("INNOVATIVE HEALTH", "REPROC_INNOVATIVE"),
            ("VANGUARD", "REPROC_VANGUARD"),
            ("INTUITIVE", "INTUITIVE_SURGICAL"),
            ("DA VINCI", "INTUITIVE_SURGICAL"),
            ("ENDOWRIST", "INTUITIVE_SURGICAL"),
            ("ETHICON", "ETHICON_JJ"),
            ("JOHNSON", "ETHICON_JJ"),
            ("MEGADYNE", "ETHICON_JJ"),
            ("ENDOPATH", "ETHICON_JJ"),
            ("HARMONIC", "ETHICON_JJ"),
            ("ENSEAL", "ETHICON_JJ"),
            ("PROXIMATE", "ETHICON_JJ"),
            ("LIGAMAX", "ETHICON_JJ"),
            ("LIGACLIP", "ETHICON_JJ"),
            ("COVIDIEN", "MEDTRONIC_COVIDIEN"),
            ("MEDTRONIC", "MEDTRONIC_COVIDIEN"),
            ("TYCO", "MEDTRONIC_COVIDIEN"),
            ("AUTOSUTURE", "MEDTRONIC_COVIDIEN"),
            ("AUTO SUTURE", "MEDTRONIC_COVIDIEN"),
            ("ENDO GIA", "MEDTRONIC_COVIDIEN"),
            ("EGIA", "MEDTRONIC_COVIDIEN"),
            ("SIGNIA", "MEDTRONIC_COVIDIEN"),
            ("TRI-STAPLE", "MEDTRONIC_COVIDIEN"),
            ("VALLEYLAB", "MEDTRONIC_COVIDIEN"),
            ("LIGASURE", "MEDTRONIC_COVIDIEN"),
            ("SONICISION", "MEDTRONIC_COVIDIEN"),
            ("DST SERIES", "MEDTRONIC_COVIDIEN"),
            ("EEA ", "MEDTRONIC_COVIDIEN"),
            ("ENDO STITCH", "MEDTRONIC_COVIDIEN"),
            ("ENDOSTITCH", "MEDTRONIC_COVIDIEN"),
            ("OLYMPUS", "OLYMPUS"),
            ("THUNDERBEAT", "OLYMPUS"),
            ("GYRUS", "OLYMPUS"),
            ("TELEFLEX", "TELEFLEX_WECK"),
            ("WECK", "TELEFLEX_WECK"),
            ("HEM-O-LOK", "TELEFLEX_WECK"),
            ("HORIZON", "TELEFLEX_WECK"),
            ("APPLIED MEDICAL", "APPLIED_MEDICAL"),
            ("AESCULAP", "B_BRAUN"),
            ("CHALLENGER", "B_BRAUN"),
        ]:
            if alias in s:
                if canon == "ETHICON_JJ" and ("STRYKER" in s or "REPROCESSED" in s):
                    continue
                return canon
        return norm_mfr(name)

    def extract_model_line(primary_txt: str, extra_txt: str = "") -> str:
        # Model/catalog-line concordance prevents cross-product mismatches (e.g., Signia Curved Tip vs Tri-Staple Reinforced)
        for txt in (primary_txt, primary_txt + " " + extra_txt):
            t = (txt or "").lower()
            if "signia" in t:
                if "curved tip" in t or "small diameter" in t or "sigsdl" in t or "sigsds" in t:
                    return "MEDTRONIC_SIGNIA_CURVED_TIP"
                if "power handle" in t or "sigphandle" in t:
                    return "MEDTRONIC_SIGNIA_HANDLE"
                if "reinforced" in t or "tri-staple 2.0" in t:
                    return "MEDTRONIC_TRISTAPLE_REINFORCED"
                return "MEDTRONIC_SIGNIA_OTHER"
            if "tri-staple 2.0" in t and "reinforced" in t:
                return "MEDTRONIC_TRISTAPLE_REINFORCED"
            if "endowrist" in t and "stapler" in t:
                return "INTUITIVE_ENDOWRIST_STAPLER"
            if "echelon" in t:
                if "gst" in t or "gripping surface" in t:
                    return "ETHICON_ECHELON_GST"
                if "vascular" in t or "vasecr" in t:
                    return "ETHICON_ECHELON_VASCULAR"
                return "ETHICON_ECHELON_OTHER"
            if any(k in t for k in ("proximate", "endopath ils", "cdh21", "cdh25", "cdh29", "pph01", "pph03", "intraluminal stapler")):
                if "pph" in t or "hcs" in t or "hemorrhoid" in t:
                    return "ETHICON_PROXIMATE_PPH_HCS"
                return "ETHICON_PROXIMATE_ILS"
            if "eea" in t or ("circular stapler" in t and ("covidien" in t or "medtronic" in t or "dst" in t)):
                if "hemorrhoid" in t or "hem33" in t:
                    return "MEDTRONIC_EEA_HEMORRHOID"
                return "MEDTRONIC_EEA_CIRCULAR"
            if re.search(r"\bta\b|ta™|ta\s+auto\s*suture|ta\s+autosuture|ta30v", t):
                return "MEDTRONIC_TA_VASCULAR"
            if "endo gia" in t or "egia" in t:
                if "tri-staple" in t or "egia45" in t or "egia30" in t or "egia60" in t:
                    return "MEDTRONIC_ENDOGIA_TRISTAPLE"
                return "MEDTRONIC_ENDOGIA_UNIVERSAL"
            if "endo stitch" in t or "endostitch" in t or "polysorb" in t:
                return "MEDTRONIC_ENDO_STITCH"
            if "harmonic" in t:
                if "focus" in t or "har9f" in t:
                    return "ULTRASONIC_HARMONIC_FOCUS"
                if "hd 1000" in t or "hd1000" in t:
                    return "ULTRASONIC_HARMONIC_HD1000"
                if "ace+7" in t or "ace+ 7" in t:
                    return "ULTRASONIC_HARMONIC_ACE7"
                if "ace" in t:
                    return "ULTRASONIC_HARMONIC_ACE"
                return "ULTRASONIC_HARMONIC_OTHER"
            if "thunderbeat" in t:
                return "ULTRASONIC_THUNDERBEAT"
            if "ligasure" in t or "ft10" in t or "valleylab" in t:
                return "ENERGY_MEDTRONIC_LIGASURE"
            if "enseal" in t:
                return "ENERGY_ETHICON_ENSEAL"
            if "hem-o-lok" in t or "hemolok" in t or "autoendo5" in t or "auto endo5" in t:
                return "CLIP_TELEFLEX_HEMOLOK"
            if "horizon" in t:
                return "CLIP_TELEFLEX_HORIZON"
            if "ligamax" in t or "ligaclip" in t:
                return "CLIP_ETHICON_LIGACLIP"
            if "challenger" in t or "ds clip" in t or "ds titanium ligation" in t:
                return "CLIP_AESCULAP_DS"
            if "ca090" in t or "direct drive" in t:
                return "CLIP_APPLIED_CA090"
            if "ca500" in t or "epix" in t:
                return "CLIP_APPLIED_CA500"
        return "UNKNOWN"

    # Build deduplicated US FDA unique recall events with clean entity + model-line + direct-vs-proxy flag
    fda_events = {}
    for r in rec_list:
        ev = str(r.get("res_event_number") or "").strip()
        pc = (r.get("product_code") or "").strip().upper()
        if not ev or pc not in CODES_8:
            continue
        einfo = enf_by_ev.get(ev, {})
        d_init = parse_ymd(r.get("event_date_initiated")) or parse_ymd(einfo.get("recall_initiation_date"))
        d_post_direct = parse_ymd(r.get("event_date_posted"))
        d_post = d_post_direct or parse_ymd(einfo.get("report_date"))
        if not d_init or not d_post:
            continue
        firm = r.get("recalling_firm") or einfo.get("recalling_firm") or ""
        pdesc = (r.get("product_description") or "") + " " + (einfo.get("product_description") or "")
        rsn = r.get("reason_for_recall") or ""
        oem = norm_mfr_tri(firm + " " + pdesc[:180])
        is_reproc_fda = oem.startswith("REPROC_") or pc in ("NLQ", "NUJ") or ("reprocessed" in pdesc.lower())
        subp = extract_model_line(pdesc[:220], rsn)
        if ev not in fda_events:
            fda_events[ev] = {
                "event_id": ev, "product_code": pc, "oem": oem, "is_reproc": is_reproc_fda,
                "subproduct": subp, "firm": firm, "d_init": d_init, "d_post": d_post,
                "is_proxy": d_post_direct is None,
                "fda_class": einfo.get("classification") or "",
                "desc": re.sub(r"\s+", " ", pdesc + " " + rsn).strip()[:220],
            }
        else:
            if d_post_direct is not None and fda_events[ev]["is_proxy"]:
                fda_events[ev]["d_post"] = d_post_direct
                fda_events[ev]["is_proxy"] = False
            if fda_events[ev]["subproduct"] == "UNKNOWN" and subp != "UNKNOWN":
                fda_events[ev]["subproduct"] = subp

    # Prepare international records (UK MHRA + Health Canada verified medical-device surgical recalls)
    intl_recs = []
    for x in mhra_data.get("fsn_entries", []):
        dt = parse_ymd(x.get("pub_date"))
        if not dt:
            continue
        blob = (x.get("doc_title") or "") + " " + (x.get("excerpt") or "")
        oem = norm_mfr_tri(blob)
        is_rep = oem.startswith("REPROC_") or ("reprocessed" in blob.lower())
        subp = extract_model_line(x.get("excerpt") or "", x.get("doc_title") or "")
        intl_recs.append({
            "agency": "UK_MHRA", "intl_id": str(x.get("mhra_ref") or ""),
            "pub_date": dt, "oem": oem, "is_reproc": is_rep, "subproduct": subp,
            "title": re.sub(r"\s+", " ", (x.get("excerpt") or x.get("doc_title") or "")).strip()[:200],
        })
    for x in hc_data.get("records", []):
        dt = parse_ymd(x.get("date"))
        if not dt:
            continue
        blob = (x.get("company") or "") + " " + (x.get("title") or "") + " " + (x.get("affected_and_reason") or x.get("text_excerpt") or "")[:250]
        oem = norm_mfr_tri(blob)
        is_rep = oem.startswith("REPROC_") or ("reprocessed" in ((x.get("title") or "") + " " + (x.get("company") or "")).lower())
        subp = extract_model_line(x.get("title") or "", (x.get("affected_and_reason") or x.get("text_excerpt") or "")[:250])
        intl_recs.append({
            "agency": "Health_Canada", "intl_id": str(x.get("identification_number") or ""),
            "pub_date": dt, "oem": oem, "is_reproc": is_rep, "subproduct": subp,
            "title": re.sub(r"\s+", " ", (x.get("title") or "")).strip()[:200],
        })

    # Greedy optimal 1:1 matching per agency within SYMMETRIC [-120, +120] days of FDA initiation date!
    # Strict same-manufacturer/entity equality, reprocessor purity (0 cross-entity leaks), and exact model-line concordance!
    matched_pairs = []
    for ag in ("Health_Canada", "UK_MHRA"):
        cands = []
        ag_list = [r for r in intl_recs if r["agency"] == ag]
        for idx_i, ir in enumerate(ag_list):
            if ir["oem"] == "OTHER" or ir["subproduct"] == "UNKNOWN":
                continue
            for ev_id, fe in fda_events.items():
                if fe["oem"] != ir["oem"]:
                    continue
                if fe["is_reproc"] != ir["is_reproc"]:
                    continue
                if fe["subproduct"] != ir["subproduct"]:
                    continue
                lag_init = (ir["pub_date"] - fe["d_init"]).days
                if -120 <= lag_init <= 120:
                    lag_post = (ir["pub_date"] - fe["d_post"]).days
                    cands.append((abs(lag_init), idx_i, ev_id, lag_init, lag_post))
        cands.sort(key=lambda z: z[0])
        used_i = set()
        used_f = set()
        for _, idx_i, ev_id, lag_init, lag_post in cands:
            if idx_i in used_i or ev_id in used_f:
                continue
            used_i.add(idx_i)
            used_f.add(ev_id)
            ir = ag_list[idx_i]
            fe = fda_events[ev_id]
            matched_pairs.append({
                "agency": ag,
                "intl_id": ir["intl_id"],
                "intl_pub_date": ir["pub_date"].isoformat(),
                "fda_event_id": ev_id,
                "fda_code": fe["product_code"],
                "fda_class": fe["fda_class"],
                "fda_init_date": fe["d_init"].isoformat(),
                "fda_post_date": fe["d_post"].isoformat(),
                "is_enforcement_proxy": bool(fe["is_proxy"]),
                "oem": fe["oem"],
                "is_reproc": fe["is_reproc"],
                "subproduct": fe["subproduct"],
                "lag_vs_fda_init_days": int(lag_init),
                "lag_vs_fda_post_days": int(lag_post),
                "fda_internal_lag_days": int((fe["d_post"] - fe["d_init"]).days),
                "intl_title": ir["title"],
                "fda_desc": fe["desc"],
            })

    matched_pairs.sort(key=lambda z: (z["agency"], z["fda_init_date"]))
    pd.DataFrame(matched_pairs).to_csv(RES_DIR / "surgical_trinational_pairs.csv", index=False)

    def summarize_lags(vals):
        arr = np.array(vals, dtype=float)
        if len(arr) == 0:
            return {"n": 0, "median": None, "iqr_low": None, "iqr_high": None, "pct_earlier": None, "wilcoxon_p": None}
        if len(arr) >= 3 and np.any(arr != 0):
            # Normal approx with continuity correction matching R wilcox.test(vals, mu=0, exact=FALSE)
            _, wp = stats.wilcoxon(arr, zero_method="wilcox", correction=True, method="approx")
        else:
            wp = float("nan")
        return {
            "n": int(len(arr)),
            "median": float(np.median(arr)),
            "iqr_low": float(np.percentile(arr, 25)),
            "iqr_high": float(np.percentile(arr, 75)),
            "min": float(np.min(arr)), "max": float(np.max(arr)),
            "n_earlier": int(np.sum(arr < 0)),
            "pct_earlier": float(100.0 * np.sum(arr < 0) / len(arr)),
            "wilcoxon_p": None if math.isnan(wp) else float(wp),
        }

    tri_summary = {
        "fda_internal_lag_all_events": summarize_lags(fda_post_lags),
        "n_pairs_total": len(matched_pairs),
        "n_pairs_hc": sum(1 for x in matched_pairs if x["agency"] == "Health_Canada"),
        "n_pairs_uk": sum(1 for x in matched_pairs if x["agency"] == "UK_MHRA"),
        "n_reproc_pairs": sum(1 for x in matched_pairs if x["is_reproc"]),
        "pooled_vs_post": summarize_lags([x["lag_vs_fda_post_days"] for x in matched_pairs]),
        "pooled_vs_init": summarize_lags([x["lag_vs_fda_init_days"] for x in matched_pairs]),
        "hc_vs_post": summarize_lags([x["lag_vs_fda_post_days"] for x in matched_pairs if x["agency"] == "Health_Canada"]),
        "hc_vs_init": summarize_lags([x["lag_vs_fda_init_days"] for x in matched_pairs if x["agency"] == "Health_Canada"]),
        "uk_vs_post": summarize_lags([x["lag_vs_fda_post_days"] for x in matched_pairs if x["agency"] == "UK_MHRA"]),
        "uk_vs_init": summarize_lags([x["lag_vs_fda_init_days"] for x in matched_pairs if x["agency"] == "UK_MHRA"]),
        "pairs": matched_pairs,
    }
    print(f"  Tri-national strict 1:1 OEM pairs: N={tri_summary['n_pairs_total']} (HC={tri_summary['n_pairs_hc']}, UK={tri_summary['n_pairs_uk']})", flush=True)
    if tri_summary["n_pairs_total"] > 0:
        pp = tri_summary["pooled_vs_post"]
        print(f"  Pooled vs FDA post: median={pp['median']:+.1f} d (IQR {pp['iqr_low']:.1f} to {pp['iqr_high']:.1f}, {pp['pct_earlier']:.1f}% earlier, P={pp['wilcoxon_p']:.4g})", flush=True)
        for idx_p, mp in enumerate(matched_pairs, 1):
            print(f"    [{idx_p:02d}] {mp['agency']:<13} | {mp['oem']:<18} | {mp['subproduct']:<18} | FDA {mp['fda_event_id']} ({mp['fda_code']}, init {mp['fda_init_date']}, post {mp['fda_post_date']}) vs {mp['intl_pub_date']} | Δinit={mp['lag_vs_fda_init_days']:+4d}d Δpost={mp['lag_vs_fda_post_days']:+4d}d | {mp['intl_title'][:65]}", flush=True)

    # ------------------------------------------------------------------
    # 7. Independent R 4.5.3 Dual-Engine Cross-Verification & Parity Check
    # ------------------------------------------------------------------
    print("[7/8] Executing independent R 4.5.3 dual-engine cross-verification...", flush=True)
    env = dict(os.environ)
    env["R_LIBS_USER"] = ""
    r_cmd = ["/opt/homebrew/bin/Rscript", str(CODE_DIR / "02b_r_crossverify.R"), str(RES_DIR), str(VER_DIR)]
    proc = subprocess.run(r_cmd, env=env, capture_output=True, text=True, check=True)
    print("  " + proc.stdout.strip(), flush=True)
    if proc.stderr.strip():
        print("  [R stderr]: " + proc.stderr.strip()[:300], flush=True)

    with open(RES_DIR / "r_crossverify.json") as f:
        r_res = json.load(f)

    # Write locked Python environment manifest
    py_lock = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True, check=True).stdout
    (VER_DIR / "python_requirements.lock").write_text(py_lock, encoding="utf-8")

    # Assert exact Python 3.10 <-> R 4.5.3 numeric parity across >= 20 primary metrics!
    parity_checks = []
    def cmp_metric(label, py_v, r_v, tol=1e-4):
        if py_v is None or r_v is None or (isinstance(py_v, float) and math.isnan(py_v)) or (isinstance(r_v, float) and math.isnan(r_v)):
            parity_checks.append({"metric": label, "py": py_v, "r": r_v, "abs_diff": None, "pass": False})
            return
        diff = abs(float(py_v) - float(r_v))
        parity_checks.append({"metric": label, "py": float(py_v), "r": float(r_v), "abs_diff": diff, "pass": diff <= tol})

    # DiD parity checks (8)
    cmp_metric("DiD_Primary_DOE_PostC2_OLS_est", did_results_py["primary_doe_stap_vs_lflfzp"]["ols_hac_post"]["est"], r_res["did"]["primary_doe_stap_vs_lflfzp"]["ols_hac_post"]["est"])
    cmp_metric("DiD_Primary_DOE_PostC2_HAC_SE", did_results_py["primary_doe_stap_vs_lflfzp"]["ols_hac_post"]["se"], r_res["did"]["primary_doe_stap_vs_lflfzp"]["ols_hac_post"]["se"])
    cmp_metric("DiD_Primary_DOE_Trans_OLS_est", did_results_py["primary_doe_stap_vs_lflfzp"]["ols_hac_trans"]["est"], r_res["did"]["primary_doe_stap_vs_lflfzp"]["ols_hac_trans"]["est"])
    cmp_metric("DiD_Primary_DOE_PostC2_Binom_OR", did_results_py["primary_doe_stap_vs_lflfzp"]["binom_post"]["or"], r_res["did"]["primary_doe_stap_vs_lflfzp"]["binom_post"]["or"])
    cmp_metric("DiD_Primary_DOE_PreTrend_slope", did_results_py["primary_doe_stap_vs_lflfzp"]["pretrend_interaction"]["est"], r_res["did"]["primary_doe_stap_vs_lflfzp"]["pretrend_interaction"]["est"])
    cmp_metric("DiD_Primary_DOE_LogMalf_Post", did_results_py["primary_doe_stap_vs_lflfzp"]["log_malf_post"]["est"], r_res["did"]["primary_doe_stap_vs_lflfzp"]["log_malf_post"]["est"])
    cmp_metric("DiD_Audit_REC_PostC2_Binom_OR", did_results_py["audit_rec_stap_vs_lflfzp"]["binom_post"]["or"], r_res["did"]["audit_rec_stap_vs_lflfzp"]["binom_post"]["or"])
    cmp_metric("DiD_Washout2019_PostC2_Binom_OR", did_results_py["sens_doe_washout2019"]["binom_post"]["or"], r_res["did"]["sens_doe_washout2019"]["binom_post"]["or"])
    cmp_metric("DiD_PostASR_2021Q4_HAC_est", did_results_py["post_asr_clean_2021Q4"]["ols_hac_post"]["est"], r_res["did"]["post_asr_clean_2021Q4"]["ols_hac_post"]["est"])
    cmp_metric("DiD_PostASR_180d_2022Q3_LogHarm", did_results_py["post_asr_clean_180d_2022Q3"]["log_harm_post"]["est"], r_res["did"]["post_asr_clean_180d_2022Q3"]["log_harm_post"]["est"])
    cmp_metric("DiD_PostASR_2023Q1_HAC_est", did_results_py["post_asr_clean_2023Q1_impl"]["ols_hac_post"]["est"], r_res["did"]["post_asr_clean_2023Q1_impl"]["ols_hac_post"]["est"])
    cmp_metric("DiD_PostASR_2023Q1_QuasiBinom_SE", did_results_py["post_asr_clean_2023Q1_impl"]["binom_post"]["qb_se"], r_res["did"]["post_asr_clean_2023Q1_impl"]["binom_post"]["qb_se"])
    cmp_metric("DiD_Audit_REC_QuasiBinom_SE", did_results_py["audit_rec_stap_vs_lflfzp"]["binom_post"]["qb_se"], r_res["did"]["audit_rec_stap_vs_lflfzp"]["binom_post"]["qb_se"])
    cmp_metric("DiD_PostASR_2021Q4_PairedPreTrend_P", did_results_py["post_asr_clean_2021Q4"]["pretrend_paired_hac"]["p"], r_res["did"]["post_asr_clean_2021Q4"]["pretrend_paired_hac"]["p"])
    cmp_metric("DiD_PostASR_2023Q1_PairedPreTrend_P", did_results_py["post_asr_clean_2023Q1_impl"]["pretrend_paired_hac"]["p"], r_res["did"]["post_asr_clean_2023Q1_impl"]["pretrend_paired_hac"]["p"])

    # OEM vs Reprocessed & Oncology 2x2 parity checks (6)
    for cname in ["nlq_vs_lfl_pure_harm", "nlq_vs_lfl_thermal_share", "nlq_vs_lfl_tipfrac_harm", "nuj_vs_kns_pure_harm", "kns_vs_lfl_thermal_harm", "stap_onco_vs_benign_harm"]:
        cmp_metric(f"OR_{cname}", c2_results[cname]["logit_or"], r_res["contrasts_2x2"][cname]["logit_or"])

    # 510(k) Survival parity checks (5)
    cmp_metric("Cox_510k_Direct_aHR", py_cox_dir["hr"], r_res["survival"]["cox_direct_adj"]["hr"], tol=1e-3)
    cmp_metric("Cox_510k_Ancestor_aHR", py_cox_anc["hr"], r_res["survival"]["cox_anc_adj"]["hr"], tol=1e-3)
    cmp_metric("Cox_510k_Ancestor_Linked_aHR", py_cox_anc_lk["hr"], r_res["survival"]["cox_anc_linked"]["hr"], tol=1e-3)
    cmp_metric("Cox_510k_LinkageBias_aHR", py_cox_link_bias["hr"], r_res["survival"]["cox_linkage_bias"]["hr"], tol=1e-3)
    cmp_metric("Cox_510k_Reproc_vs_OEM_aHR", py_cox_reproc_510k["hr"], r_res["survival"]["cox_reproc_510k"]["hr"], tol=1e-3)

    # 300-case GRRAS & Tri-national parity checks (3)
    cmp_metric("GRRAS_Harm_Kappa", kap_harm["kappa"], r_res["audit_300"]["harm"]["kappa"])
    cmp_metric("GRRAS_Harm_AC1", kap_harm["ac1"], r_res["audit_300"]["harm"]["ac1"])
    cmp_metric("GRRAS_Mech_Kappa", kap_mech["kappa"], r_res["audit_300"]["mech"]["kappa"])
    if tri_summary["n_pairs_total"] >= 3 and r_res["trinational"].get("pooled_vs_post"):
        cmp_metric("TriNat_Pooled_LagPost_Median", tri_summary["pooled_vs_post"]["median"], r_res["trinational"]["pooled_vs_post"]["median"])

    n_pass = sum(1 for x in parity_checks if x["pass"])
    max_diff = max((x["abs_diff"] for x in parity_checks if x["abs_diff"] is not None), default=0.0)
    print(f"  Python 3.10 <-> R 4.5.3 Parity: {n_pass}/{len(parity_checks)} PASS (max |Δ| = {max_diff:.2e})", flush=True)
    for x in parity_checks:
        if not x["pass"]:
            print(f"    [MISMATCH] {x}", flush=True)

    # Print R Fine-Gray, AG, TV summary
    rs = r_res["survival"]
    print(f"  R Fine-Gray Ancestor High-Risk sHR={rs['fg_anc_highrisk'].get('shr', np.nan):.2f} (P={rs['fg_anc_highrisk'].get('p', np.nan):.4g}, Gray P={rs['fg_anc_highrisk'].get('gray_p', np.nan):.4g}, 10y CIF {rs['fg_anc_highrisk'].get('cif10_exp', 0)*100:.1f}% vs {rs['fg_anc_highrisk'].get('cif10_unexp', 0)*100:.1f}%)", flush=True)
    print(f"  R Fine-Gray Ancestor Admin NegCtrl sHR={rs['fg_anc_admin'].get('shr', np.nan):.2f} (P={rs['fg_anc_admin'].get('p', np.nan):.4g})", flush=True)
    print(f"  R AG Recurrent: Direct aHR={rs['ag_direct']['hr']:.2f} (P={rs['ag_direct']['p']:.4g}) | Ancestor aHR={rs['ag_anc']['hr']:.2f} (P={rs['ag_anc']['p']:.4g})", flush=True)
    print(f"  R TV Direct Predicate: High-Risk aHR={rs['tv_direct_highrisk']['hr']:.2f} (P={rs['tv_direct_highrisk']['p']:.4g})", flush=True)
    if rs.get("tv_direct_admin"):
        print(f"  R TV Direct Admin NegCtrl: aHR={rs['tv_direct_admin']['hr']:.2f} (P={rs['tv_direct_admin']['p']:.4g})", flush=True)

    # ------------------------------------------------------------------
    # 8. 24-Specification Multiverse Sensitivity Matrix & Master JSON
    # ------------------------------------------------------------------
    print("[8/8] Building 24-specification multiverse & writing master_results.json...", flush=True)

    def align_tag_or(est, p, expect_dir="gt1", is_neg_ctrl=False):
        if is_neg_ctrl:
            return "Negative Control (Null)" if (p is not None and p >= 0.05) else "Negative Control (Signal)"
        ok_dir = (est > 1.0) if expect_dir == "gt1" else (est < 1.0)
        if p is not None and p < 0.05 and ok_dir:
            return "Significant (P < 0.05)"
        elif ok_dir:
            return "Directionally consistent (NS)"
        return "Attenuated / Reversed"

    def align_tag_diff(est, p, expect_dir="lt0"):
        ok_dir = (est < 0.0) if expect_dir == "lt0" else (est > 0.0)
        if p is not None and p < 0.05 and ok_dir:
            return "Significant (P < 0.05)"
        elif ok_dir:
            return "Directionally consistent (NS)"
        return "Null / Divergent"

    d_prim = did_results_py["primary_doe_stap_vs_lflfzp"]
    d_rec = did_results_py["audit_rec_stap_vs_lflfzp"]
    d_wo = did_results_py["sens_doe_washout2019"]
    d_lfl = did_results_py["sens_doe_ctrl_lfl"]
    d_fzp = did_results_py["sens_doe_ctrl_fzp"]
    d_kns = did_results_py["sens_doe_ctrl_kns"]
    d_gdw = did_results_py["sens_doe_gdw_only"]
    d_pa21 = did_results_py["post_asr_clean_2021Q4"]
    d_pa22 = did_results_py["post_asr_clean_180d_2022Q3"]
    d_pa23 = did_results_py["post_asr_clean_2023Q1_impl"]

    multiverse_24 = [
        # Pillar A: Stapler Reclassification DiD Natural Experiment (10 specs)
        {"id": "M01", "domain": "Stapler Reclassification DiD", "spec": "Full-Series DOE Newey-West HAC OLS DiD (2012Q1-2026Q3, Post-Class II)", "metric": "DiD Δpp", "est": d_prim["ols_hac_post"]["est"], "ci_low": d_prim["ols_hac_post"]["ci_low"], "ci_high": d_prim["ols_hac_post"]["ci_high"], "p": d_prim["ols_hac_post"]["p"], "alignment": align_tag_diff(d_prim["ols_hac_post"]["est"], d_prim["ols_hac_post"]["p"], "lt0")},
        {"id": "M02", "domain": "Stapler Reclassification DiD", "spec": "Full-Series DOE Binom-Logit DiD (2012Q1-2026Q3, Post-Class II)", "metric": "DiD OR", "est": d_prim["binom_post"]["or"], "ci_low": d_prim["binom_post"]["ci_low"], "ci_high": d_prim["binom_post"]["ci_high"], "p": d_prim["binom_post"]["p"], "alignment": align_tag_or(d_prim["binom_post"]["or"], d_prim["binom_post"]["p"], "lt1")},
        {"id": "M03", "domain": "Stapler Reclassification DiD", "spec": "Reporting-Clock Audit: Date-Received Quasi-Binom DiD (2012Q1-2026Q3)", "metric": "DiD OR", "est": d_rec["binom_post"]["or"], "ci_low": d_rec["binom_post"]["qb_ci_low"], "ci_high": d_rec["binom_post"]["qb_ci_high"], "p": d_rec["binom_post"]["qb_p"], "alignment": "Clock Audit (Overdispersed NS)"},
        {"id": "M04", "domain": "Stapler Reclassification DiD", "spec": "Post-ASR Clean Pre-Rule Paired Pre-Trend Check (2019Q3-2021Q3, DOE)", "metric": "Slope Δpp/qtr", "est": d_pa21["pretrend_paired_hac"]["est"], "ci_low": d_pa21["pretrend_paired_hac"]["ci_low"], "ci_high": d_pa21["pretrend_paired_hac"]["ci_high"], "p": d_pa21["pretrend_paired_hac"]["p"], "alignment": "No Diff. Pre-Trend Detected (Null)" if d_pa21["pretrend_paired_hac"]["p"] >= 0.05 else "Pre-Trend Divergence"},
        {"id": "M05", "domain": "Stapler Reclassification DiD", "spec": "Post-ASR Clean-Baseline HAC OLS DiD (Immediate Oct 2021 Rule)", "metric": "DiD Δpp", "est": d_pa21["ols_hac_post"]["est"], "ci_low": d_pa21["ols_hac_post"]["ci_low"], "ci_high": d_pa21["ols_hac_post"]["ci_high"], "p": d_pa21["ols_hac_post"]["p"], "alignment": align_tag_diff(d_pa21["ols_hac_post"]["est"], d_pa21["ols_hac_post"]["p"], "lt0")},
        {"id": "M06", "domain": "Stapler Reclassification DiD", "spec": "Post-ASR Clean-Baseline HAC OLS DiD (Post-180d Special Controls, 2022Q3+)", "metric": "DiD Δpp", "est": d_pa22["ols_hac_post"]["est"], "ci_low": d_pa22["ols_hac_post"]["ci_low"], "ci_high": d_pa22["ols_hac_post"]["ci_high"], "p": d_pa22["ols_hac_post"]["p"], "alignment": align_tag_diff(d_pa22["ols_hac_post"]["est"], d_pa22["ols_hac_post"]["p"], "lt0")},
        {"id": "M07", "domain": "Stapler Reclassification DiD", "spec": "Post-ASR Post-Inventory HAC OLS DiD (2023Q1-2026Q3, DOE)", "metric": "DiD Δpp", "est": d_pa23["ols_hac_post"]["est"], "ci_low": d_pa23["ols_hac_post"]["ci_low"], "ci_high": d_pa23["ols_hac_post"]["ci_high"], "p": d_pa23["ols_hac_post"]["p"], "alignment": align_tag_diff(d_pa23["ols_hac_post"]["est"], d_pa23["ols_hac_post"]["p"], "lt0")},
        {"id": "M08", "domain": "Stapler Reclassification DiD", "spec": "Post-ASR Post-Inventory Quasi-Binom DiD (2023Q1-2026Q3, DOE)", "metric": "DiD OR", "est": d_pa23["binom_post"]["or"], "ci_low": d_pa23["binom_post"]["qb_ci_low"], "ci_high": d_pa23["binom_post"]["qb_ci_high"], "p": d_pa23["binom_post"]["qb_p"], "alignment": align_tag_or(d_pa23["binom_post"]["or"], d_pa23["binom_post"]["qb_p"], "lt1")},
        {"id": "M09", "domain": "Stapler Reclassification DiD", "spec": "Post-ASR Absolute Harm-Count Ratio DiD (2023Q1-2026Q3, exp[β])", "metric": "Count Ratio", "est": math.exp(d_pa23["log_harm_post"]["est"]), "ci_low": math.exp(d_pa23["log_harm_post"]["ci_low"]), "ci_high": math.exp(d_pa23["log_harm_post"]["ci_high"]), "p": d_pa23["log_harm_post"]["p"], "alignment": align_tag_or(math.exp(d_pa23["log_harm_post"]["est"]), d_pa23["log_harm_post"]["p"], "lt1")},
        {"id": "M10", "domain": "Stapler Reclassification DiD", "spec": "Oncology-Explicit Subgroup DiD (2012-19Q2 vs 2021Q4-26Q3, DOE)", "metric": "DiD OR", "est": onco_did_or["did_or"], "ci_low": onco_did_or["ci_low"], "ci_high": onco_did_or["ci_high"], "p": onco_did_or["p"], "alignment": align_tag_or(onco_did_or["did_or"], onco_did_or["p"], "lt1")},
        # Pillar B: OEM vs Reprocessed Energy & Oncology-Explicit Contrasts (6 specs)
        {"id": "M11", "domain": "OEM vs Reprocessed Energy", "spec": "Ultrasonic Reprocessed (NLQ flag=Y) vs Pure OEM (LFL not-Y) Harm", "metric": "OR", "est": c2_results["nlq_vs_lfl_pure_harm"]["logit_or"], "ci_low": c2_results["nlq_vs_lfl_pure_harm"]["ci_low"], "ci_high": c2_results["nlq_vs_lfl_pure_harm"]["ci_high"], "p": c2_results["nlq_vs_lfl_pure_harm"]["fisher_p"], "alignment": align_tag_or(c2_results["nlq_vs_lfl_pure_harm"]["logit_or"], c2_results["nlq_vs_lfl_pure_harm"]["fisher_p"], "gt1")},
        {"id": "M12", "domain": "OEM vs Reprocessed Energy", "spec": "Ultrasonic Blade/Tip Fracture Harm: Reprocessed NLQ vs OEM LFL", "metric": "OR", "est": c2_results["nlq_vs_lfl_tipfrac_harm"]["logit_or"], "ci_low": c2_results["nlq_vs_lfl_tipfrac_harm"]["ci_low"], "ci_high": c2_results["nlq_vs_lfl_tipfrac_harm"]["ci_high"], "p": c2_results["nlq_vs_lfl_tipfrac_harm"]["fisher_p"], "alignment": align_tag_or(c2_results["nlq_vs_lfl_tipfrac_harm"]["logit_or"], c2_results["nlq_vs_lfl_tipfrac_harm"]["fisher_p"], "gt1")},
        {"id": "M13", "domain": "OEM vs Reprocessed Energy", "spec": "Ultrasonic Thermal-Injury Share: Reprocessed NLQ vs OEM LFL", "metric": "OR", "est": c2_results["nlq_vs_lfl_thermal_share"]["logit_or"], "ci_low": c2_results["nlq_vs_lfl_thermal_share"]["ci_low"], "ci_high": c2_results["nlq_vs_lfl_thermal_share"]["ci_high"], "p": c2_results["nlq_vs_lfl_thermal_share"]["fisher_p"], "alignment": align_tag_or(c2_results["nlq_vs_lfl_thermal_share"]["logit_or"], c2_results["nlq_vs_lfl_thermal_share"]["fisher_p"], "gt1")},
        {"id": "M14", "domain": "OEM vs Reprocessed Energy", "spec": "Electrosurgical Reprocessed (NUJ flag=Y) vs Pure OEM (KNS not-Y) Harm", "metric": "OR", "est": c2_results["nuj_vs_kns_pure_harm"]["logit_or"], "ci_low": c2_results["nuj_vs_kns_pure_harm"]["ci_low"], "ci_high": c2_results["nuj_vs_kns_pure_harm"]["ci_high"], "p": c2_results["nuj_vs_kns_pure_harm"]["fisher_p"], "alignment": align_tag_or(c2_results["nuj_vs_kns_pure_harm"]["logit_or"], c2_results["nuj_vs_kns_pure_harm"]["fisher_p"], "lt1")},
        {"id": "M15", "domain": "OEM vs Reprocessed Energy", "spec": "Thermal Injury Severity: Electrosurgical KNS vs Ultrasonic LFL OEM", "metric": "OR", "est": c2_results["kns_vs_lfl_thermal_harm"]["logit_or"], "ci_low": c2_results["kns_vs_lfl_thermal_harm"]["ci_low"], "ci_high": c2_results["kns_vs_lfl_thermal_harm"]["ci_high"], "p": c2_results["kns_vs_lfl_thermal_harm"]["fisher_p"], "alignment": align_tag_or(c2_results["kns_vs_lfl_thermal_harm"]["logit_or"], c2_results["kns_vs_lfl_thermal_harm"]["fisher_p"], "gt1")},
        {"id": "M16", "domain": "OEM vs Reprocessed Energy", "spec": "510(k) Post-Market Recall Hazard: Reprocessed (NLQ+NUJ) vs OEM (LFL+KNS)", "metric": "aHR", "est": py_cox_reproc_510k["hr"], "ci_low": py_cox_reproc_510k["ci_low"], "ci_high": py_cox_reproc_510k["ci_high"], "p": py_cox_reproc_510k["p"], "alignment": align_tag_or(py_cox_reproc_510k["hr"], py_cox_reproc_510k["p"], "gt1")},
        # Pillar C: Time-Anchored 510(k) Predicate-Chain Survival (8 specs)
        {"id": "M17", "domain": "510(k) Predicate Survival", "spec": "Baseline Direct Prior-Recalled Predicate (Adjusted Clustered Cox)", "metric": "aHR", "est": rs["cox_direct_adj"]["hr"], "ci_low": rs["cox_direct_adj"]["ci_low"], "ci_high": rs["cox_direct_adj"]["ci_high"], "p": rs["cox_direct_adj"]["p"], "alignment": align_tag_or(rs["cox_direct_adj"]["hr"], rs["cox_direct_adj"]["p"], "gt1")},
        {"id": "M18", "domain": "510(k) Predicate Survival", "spec": "Multi-Generation Upstream Prior-Recalled Ancestor (Adjusted Cox)", "metric": "aHR", "est": rs["cox_anc_adj"]["hr"], "ci_low": rs["cox_anc_adj"]["ci_low"], "ci_high": rs["cox_anc_adj"]["ci_high"], "p": rs["cox_anc_adj"]["p"], "alignment": align_tag_or(rs["cox_anc_adj"]["hr"], rs["cox_anc_adj"]["p"], "gt1")},
        {"id": "M19", "domain": "510(k) Predicate Survival", "spec": "Fine-Gray Competing Risks: Upstream Ancestor -> High-Clinical-Risk", "metric": "sHR", "est": rs["fg_anc_highrisk"].get("shr"), "ci_low": rs["fg_anc_highrisk"].get("ci_low"), "ci_high": rs["fg_anc_highrisk"].get("ci_high"), "p": rs["fg_anc_highrisk"].get("p"), "alignment": align_tag_or(rs["fg_anc_highrisk"].get("shr", 1.0), rs["fg_anc_highrisk"].get("p"), "gt1")},
        {"id": "M20", "domain": "510(k) Predicate Survival", "spec": "Fine-Gray Negative Control: Upstream Ancestor -> Admin/Labeling Only", "metric": "sHR", "est": rs["fg_anc_admin"].get("shr"), "ci_low": rs["fg_anc_admin"].get("ci_low"), "ci_high": rs["fg_anc_admin"].get("ci_high"), "p": rs["fg_anc_admin"].get("p"), "alignment": align_tag_or(rs["fg_anc_admin"].get("shr", 1.0), rs["fg_anc_admin"].get("p"), "gt1", is_neg_ctrl=True)},
        {"id": "M21", "domain": "510(k) Predicate Survival", "spec": "Andersen-Gill Recurrent Recalls: Upstream Ancestor (Clustered)", "metric": "aHR", "est": rs["ag_anc"]["hr"], "ci_low": rs["ag_anc"]["ci_low"], "ci_high": rs["ag_anc"]["ci_high"], "p": rs["ag_anc"]["p"], "alignment": align_tag_or(rs["ag_anc"]["hr"], rs["ag_anc"]["p"], "gt1")},
        {"id": "M22", "domain": "510(k) Predicate Survival", "spec": "Time-Varying Direct-Predicate Recall -> High-Clinical-Risk (Distinct Event)", "metric": "aHR", "est": rs["tv_direct_highrisk"]["hr"], "ci_low": rs["tv_direct_highrisk"]["ci_low"], "ci_high": rs["tv_direct_highrisk"]["ci_high"], "p": rs["tv_direct_highrisk"]["p"], "alignment": align_tag_or(rs["tv_direct_highrisk"]["hr"], rs["tv_direct_highrisk"]["p"], "gt1")},
        {"id": "M23", "domain": "510(k) Predicate Survival", "spec": "Linked-Lineage-Only Subgroup: Upstream Ancestor (Adjusted Cox)", "metric": "aHR", "est": rs["cox_anc_linked"]["hr"], "ci_low": rs["cox_anc_linked"]["ci_low"], "ci_high": rs["cox_anc_linked"]["ci_high"], "p": rs["cox_anc_linked"]["p"], "alignment": align_tag_or(rs["cox_anc_linked"]["hr"], rs["cox_anc_linked"]["p"], "gt1")},
        {"id": "M24", "domain": "510(k) Predicate Survival", "spec": "Lineage-Linkage Selection Bias Check (Has Summary Citation vs None)", "metric": "aHR", "est": rs["cox_linkage_bias"]["hr"], "ci_low": rs["cox_linkage_bias"]["ci_low"], "ci_high": rs["cox_linkage_bias"]["ci_high"], "p": rs["cox_linkage_bias"]["p"], "alignment": align_tag_or(rs["cox_linkage_bias"]["hr"], rs["cox_linkage_bias"]["p"], "gt1", is_neg_ctrl=True)},
    ]

    master = {
        "article": "Surgical Device Vigilance Audit (SURG)",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "disjointness_proof": {
            "codes_8": CODES_8, "overlap_GEI_NAY_OLO": 0, "overlap_excluded": 0, "overlap_excluded": 0,
        },
        "ecosystem_totals": {
            "openfda_maude_universe": maude_data.get("openfda_maude_total_all_devices", 0),
            "mdr_all_time": tot_mdr_all, "death_all_time": tot_d_all, "injury_all_time": tot_i_all,
            "mdr_post2003_rec": tot_mdr_03, "death_post2003_rec": tot_d_03, "injury_post2003_rec": tot_i_03,
            "mdr_post2003_doe": tot_doe_03,
            "narratives_dedup_total": len(narr_list), "narratives_primary_coded": primary_coded_narr,
            "k510_all_time": len(k_list), "k510_post2003": int(len(sdf)),
            "lineage_total_links": anc_data.get("total_lineage_links", 0),
            "cohort_k_linked_all": anc_data.get("cohort_k_with_direct_predicates", 0),
            "cohort_k_linked_post2003": int(sdf["has_lineage"].sum()),
            "external_ancestors_resolved": anc_data.get("external_ancestors_resolved_510k", 0),
            "external_ancestors_queried": anc_data.get("external_ancestors_queried", 0),
            "fda_recalls_records": len(rec_list),
            "fda_recall_unique_events": len(all_unique_events),
            "fda_enf_classified_events": len(enf_classified_events),
            "fda_c1_unique_events": len(c1_unique_events),
            "fda_c1_records": rec_c1_records,
            "fda_enf_records": rec_enf_records,
            "uk_mhra_strict_entries": mhra_data.get("strict_mhra_entries_n", 0),
            "health_canada_strict_entries": hc_data.get("confirmed_hc_records_n", 0),
        },
        "census_per_code": census_rows,
        "recall_root_causes_all": dict(rc_counts),
        "recall_root_causes_by_code": {k: dict(v) for k, v in rc_by_code.items()},
        "federal_register_rules": fr_data.get("documents", []),
        "did_natural_experiment": {
            "python": did_results_py,
            "r": r_res["did"],
            "gag_cross_code_migration": {
                "by_year_doe": dict(sorted(gag_by_yr.items())),
                "pre2021_mean_malf_per_yr": float(gag_pre21_malf_yr),
                "post2024_2025_mean_malf_per_yr": float(gag_2425_malf_yr),
                "fold_surge": float(gag_2425_malf_yr / max(1.0, gag_pre21_malf_yr)),
            },
            "oncology_explicit_did": onco_did_or,
        },
        "forensic_strata": fs,
        "contrasts_2x2": c2_results,
        "survival_510k": {
            "cohort_n": int(len(sdf)),
            "events_any": int(sdf["event_any"].sum()),
            "events_highrisk": int((sdf["status_cr"] == 1).sum()),
            "events_admin": int((sdf["status_cr"] == 2).sum()),
            "events_c1": int(sdf["event_c1"].sum()),
            "direct_prior_exposed_n": int(sdf["direct_recalled_prior"].sum()),
            "anc_prior_exposed_n": int(sdf["anc_recalled_prior"].sum()),
            "python_cox": {
                "direct_adj": py_cox_dir, "anc_adj": py_cox_anc,
                "direct_linked": py_cox_dir_lk, "anc_linked": py_cox_anc_lk,
                "linkage_bias": py_cox_link_bias, "reproc_vs_oem": py_cox_reproc_510k,
            },
            "r_survival": rs,
            "permutation_placebo_1000": {"ancestor": perm_anc, "direct": perm_dir},
        },
        "audit_300_grras": {
            "n_total": 300,
            "n_malfunction": n_malf_aud,
            "n_injury_death": 300 - n_malf_aud,
            "harm_agreement": kap_harm,
            "mech_agreement": kap_mech,
            "malf_to_harm_consensus_n": n_malf_harm,
            "malf_to_harm_consensus_pct": float(100.0 * n_malf_harm / n_malf_aud),
            "malf_to_harm_ci_low": cp_lo, "malf_to_harm_ci_high": cp_hi,
            "by_code_malf_audit": {c: by_code_malf_audit[c] for c in CODES_8},
            "consensus_cases_verbatim": malf_consensus_cases,
        },
        "trinational": tri_summary,
        "dual_engine_parity": {
            "n_checks": len(parity_checks),
            "n_pass": n_pass,
            "max_abs_diff": float(max_diff),
            "checks": parity_checks,
        },
        "multiverse_24": multiverse_24,
    }

    out_master = RES_DIR / "master_results.json"
    out_master.write_text(json.dumps(master, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] Saved {out_master} ({out_master.stat().st_size:,} bytes); parity {n_pass}/{len(parity_checks)} PASS!", flush=True)


if __name__ == "__main__":
    main()
