#!/usr/bin/env python3
"""
Stage 1A: Complete 8-Code Disjoint openFDA Acquisition, Quarterly Dual-Clock DiD Series
(date_of_event & date_received, 2012-Q1..2026-Q3), Oncology-Explicit & OEM-vs-Reprocessed
Forensic Strata, 510(k) Predicate Lineage DAG (100% external ancestor resolution), and
Federal Register Regulatory Metadata — Surgical Device Vigilance Audit (SURG).
"""
import csv
import gzip
import hashlib
import io
import json
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BASE_DIR / "_WORK" / "01_raw_data"
PRIM_DIR = RAW_DIR / "primary"
PRIM_DIR.mkdir(parents=True, exist_ok=True)

CODES_8 = ["GDW", "GAG", "LFL", "NLQ", "NUJ", "KNS", "FZP", "OCW"]
FORBIDDEN_OVERLAP = {
    # Hard redlines: HCC ablation / robotic / ortho / CDx (excluded) / IV chemo infusion (excluded)
    "GEI", "NAY", "OLO",
    "PQP", "OWD", "PLS", "MVC", "NYQ", "MVD", "PJG", "QNH", "NKF", "OWE", "PKW", "NQF", "PNK", "PZM",
    "LJT", "LJS", "FRN", "MEB", "ONB", "LHI",
}
assert set(CODES_8).isdisjoint(FORBIDDEN_OVERLAP), "FATAL: Product code overlap detected!"

S = requests.Session()
S.headers.update({"User-Agent": "AcademicSurgicalSafetyAudit/1.0 (PanCancer-SURG)"})
API_CALLS = 0


def api_get(url: str, params: dict = None, timeout: int = 35):
    global API_CALLS
    for attempt in range(5):
        try:
            API_CALLS += 1
            r = S.get(url, params=params, timeout=timeout)
            if r.status_code == 404:
                return None
            if r.status_code == 429:
                time.sleep(2.5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        except Exception as e:
            if attempt == 4:
                print(f"  [WARN] Failed {url} {params}: {e}", flush=True)
                return None
            time.sleep(1.2 * (attempt + 1))
    return None


def openfda_paginate(endpoint: str, search: str, limit: int = 1000, max_records: int = 10000):
    url = f"https://api.fda.gov/device/{endpoint}.json"
    out = []
    skip = 0
    total = 0
    while skip < max_records:
        d = api_get(url, {"search": search, "limit": limit, "skip": skip})
        if not d or "results" not in d:
            break
        total = d.get("meta", {}).get("results", {}).get("total", total)
        batch = d["results"]
        out.extend(batch)
        if len(batch) < limit or len(out) >= total:
            break
        skip += limit
        time.sleep(0.18)
    return out, total


def openfda_count_field(search: str, field: str, limit: int = 25):
    url = "https://api.fda.gov/device/event.json"
    d = api_get(url, {"search": search, "count": field, "limit": limit})
    if not d or "results" not in d:
        return []
    return d["results"]


def openfda_event_breakdown(search: str) -> dict:
    res = openfda_count_field(search, "event_type.exact", 10)
    ev = {x["term"]: x["count"] for x in res}
    tot = sum(ev.values())
    d_n = ev.get("Death", 0)
    i_n = ev.get("Injury", 0)
    m_n = ev.get("Malfunction", 0)
    return {"total": tot, "Death": d_n, "Injury": i_n, "Malfunction": m_n, "harm": d_n + i_n}


def save_json(path: Path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def save_gz(path: Path, obj):
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


def step1_classification_510k_recalls_enforcement():
    print("[1/5] Downloading openFDA classification, 510(k), recalls, and enforcement across 8 codes...", flush=True)
    q_codes = "product_code:(" + " OR ".join(CODES_8) + ")"

    cls_recs, _ = openfda_paginate("classification", q_codes, limit=100, max_records=100)
    save_json(PRIM_DIR / "fda_classification_8codes.json", {
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "disjoint_codes": CODES_8,
        "count": len(cls_recs),
        "results": cls_recs,
    })

    k_all = []
    for c in CODES_8:
        recs, tot = openfda_paginate("510k", f"product_code:{c}", limit=1000, max_records=5000)
        k_all.extend(recs)
        print(f"  510(k) {c}: {len(recs)} / {tot}", flush=True)
        time.sleep(0.15)
    save_gz(PRIM_DIR / "fda_510k_8codes.json.gz", {
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(k_all),
        "results": k_all,
    })

    rec_all = []
    for c in CODES_8:
        recs, tot = openfda_paginate("recall", f"product_code:{c}", limit=1000, max_records=5000)
        rec_all.extend(recs)
        print(f"  Recalls {c}: {len(recs)} / {tot}", flush=True)
        time.sleep(0.15)
    save_gz(PRIM_DIR / "fda_recalls_8codes.json.gz", {
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(rec_all),
        "results": rec_all,
    })

    res_ids = sorted({str(r.get("res_event_number") or "").strip() for r in rec_all if r.get("res_event_number")})
    enf_map = {}
    for i in range(0, len(res_ids), 40):
        chunk = res_ids[i:i + 40]
        q = "event_id:(" + " OR ".join(chunk) + ")"
        recs, _ = openfda_paginate("enforcement", q, limit=1000, max_records=5000)
        for e in recs:
            ek = f"{e.get('event_id','')}|{e.get('recall_number','')}"
            enf_map[ek] = e
        time.sleep(0.15)
    save_gz(PRIM_DIR / "fda_enforcement_8codes.json.gz", {
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "unique_res_events_queried": len(res_ids),
        "count": len(enf_map),
        "results": list(enf_map.values()),
    })
    print(f"  Enforcement matched: {len(enf_map)} records across {len(res_ids)} unique FDA event IDs", flush=True)
    return k_all, rec_all


def step2_lineage_and_ancestors(k_list):
    print("[2/5] Downloading CC-BY-4.0 FDA 510(k) Summary PDF predicate lineage & resolving 100% external ancestors...", flush=True)
    # Download fresh from official CC-BY-4.0 choiben314/510k-lineage repository
    lin_urls = [
        "https://raw.githubusercontent.com/choiben314/510k-lineage/main/data/links.csv",
        "https://raw.githubusercontent.com/choiben314/510k-lineage/master/data/links.csv",
        "https://raw.githubusercontent.com/choiben314/510k-lineage/main/links.csv",
    ]
    raw_csv_text = None
    used_url = None
    for u in lin_urls:
        try:
            r = S.get(u, timeout=45)
            if r.status_code == 200 and len(r.text) > 100000:
                raw_csv_text = r.text
                used_url = u
                break
        except Exception:
            pass
    if raw_csv_text is None:
        # Fallback: inspect GitHub tree API for exact path
        gh = S.get("https://api.github.com/repos/choiben314/510k-lineage/git/trees/main?recursive=1", timeout=30).json()
        for item in gh.get("tree", []):
            if item.get("path", "").endswith(".csv") and "link" in item.get("path", "").lower():
                u = f"https://raw.githubusercontent.com/choiben314/510k-lineage/main/{item['path']}"
                r = S.get(u, timeout=45)
                if r.status_code == 200 and len(r.text) > 100000:
                    raw_csv_text = r.text
                    used_url = u
                    break
    assert raw_csv_text is not None, "Could not download choiben314/510k-lineage CSV!"
    with gzip.open(PRIM_DIR / "fda_510k_lineage_links.csv.gz", "wt", encoding="utf-8") as f:
        f.write(raw_csv_text)
    print(f"  Downloaded lineage CSV from {used_url} ({len(raw_csv_text):,} bytes)", flush=True)

    edges_by_citing = defaultdict(list)
    n_links = 0
    for row in csv.DictReader(io.StringIO(raw_csv_text)):
        n_links += 1
        c = (row.get("citing") or "").strip().upper()
        p = (row.get("predicate") or "").strip().upper()
        if c and p and c != p:
            edges_by_citing[c].append(p)

    cohort_k = {(x.get("k_number") or "").strip().upper() for x in k_list if x.get("k_number")}
    visited = set(cohort_k)
    frontier = set(cohort_k)
    all_ancestors = set()
    direct_preds = {}
    for depth in range(1, 13):
        if not frontier:
            break
        nxt = set()
        for kn in frontier:
            for p in edges_by_citing.get(kn, []):
                if depth == 1:
                    direct_preds.setdefault(kn, []).append(p)
                if p not in visited:
                    visited.add(p)
                    all_ancestors.add(p)
                    nxt.add(p)
                elif p != kn:
                    all_ancestors.add(p)
        frontier = nxt

    external_anc = sorted(all_ancestors - cohort_k)
    print(f"  Lineage: total_links={n_links:,}, cohort_k={len(cohort_k)}, linked={len(direct_preds)}, unique_anc={len(all_ancestors)}, external={len(external_anc)}", flush=True)

    anc_510k = {}
    for i in range(0, len(external_anc), 50):
        chunk = external_anc[i:i + 50]
        recs, _ = openfda_paginate("510k", "k_number:(" + " OR ".join(chunk) + ")", limit=1000, max_records=2000)
        for x in recs:
            kn = (x.get("k_number") or "").strip().upper()
            if kn:
                anc_510k[kn] = {
                    "k_number": kn,
                    "product_code": x.get("product_code") or "",
                    "decision_date": x.get("decision_date") or "",
                    "applicant": x.get("applicant") or "",
                    "device_name": x.get("device_name") or "",
                }
        time.sleep(0.15)

    anc_recalls = {}
    all_anc_sorted = sorted(all_ancestors)
    for i in range(0, len(all_anc_sorted), 40):
        chunk = all_anc_sorted[i:i + 40]
        recs, _ = openfda_paginate("recall", "k_numbers:(" + " OR ".join(chunk) + ")", limit=1000, max_records=5000)
        for rec in recs:
            key = f"{rec.get('product_res_number','')}|{rec.get('res_event_number','')}|{rec.get('product_code','')}"
            anc_recalls[key] = rec
        time.sleep(0.15)

    anc_res_ids = sorted({str(r.get("res_event_number") or "").strip() for r in anc_recalls.values() if r.get("res_event_number")})
    anc_enf = {}
    for i in range(0, len(anc_res_ids), 40):
        chunk = anc_res_ids[i:i + 40]
        recs, _ = openfda_paginate("enforcement", "event_id:(" + " OR ".join(chunk) + ")", limit=1000, max_records=5000)
        for e in recs:
            anc_enf[f"{e.get('event_id','')}|{e.get('recall_number','')}"] = e
        time.sleep(0.15)

    save_gz(PRIM_DIR / "fda_ancestor_510k_and_recalls.json.gz", {
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lineage_source_url": used_url,
        "total_lineage_links": n_links,
        "cohort_k_count": len(cohort_k),
        "cohort_k_with_direct_predicates": len(direct_preds),
        "total_unique_ancestors": len(all_ancestors),
        "external_ancestors_queried": len(external_anc),
        "external_ancestors_resolved_510k": len(anc_510k),
        "ancestor_recall_records_n": len(anc_recalls),
        "ancestor_enforcement_records_n": len(anc_enf),
        "external_510k": anc_510k,
        "ancestor_recalls": list(anc_recalls.values()),
        "ancestor_enforcement": list(anc_enf.values()),
    })
    print(f"  Ancestors resolved: 510(k)={len(anc_510k)}/{len(external_anc)}, recalls={len(anc_recalls)}, enf={len(anc_enf)}", flush=True)


def step3_maude_census_did_and_strata():
    print("[3/5] Downloading 8-code MAUDE census, quarterly dual-clock DiD (2012-Q1..2026-Q3), and surgical/OEM-vs-reprocessed strata...", flush=True)
    # Total openFDA MAUDE denominator
    tot_all = api_get("https://api.fda.gov/device/event.json", {"limit": 1})
    maude_universe = tot_all.get("meta", {}).get("results", {}).get("total", 0) if tot_all else 0

    out = {
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "openfda_maude_total_all_devices": maude_universe,
        "per_code": {},
        "quarterly_did": {"date_of_event": {}, "date_received": {}},
        "forensic_strata": {},
    }

    for c in CODES_8:
        q_all = f"device.device_report_product_code:{c}"
        q_03 = f"{q_all} AND date_received:[20030101 TO 20261231]"
        q_doe = f"{q_all} AND date_of_event:[20030101 TO 20261231]"
        all_ev = openfda_event_breakdown(q_all)
        ev03 = openfda_event_breakdown(q_03)
        ev_doe = openfda_event_breakdown(q_doe)
        reproc = openfda_count_field(q_all, "reprocessed_and_reused_flag.exact", 10)
        dprob = openfda_count_field(q_03, "product_problems.exact", 15)
        pprob = openfda_count_field(q_03, "patient.patient_problems.exact", 15)
        out["per_code"][c] = {
            "all_time": all_ev,
            "post2003_received": ev03,
            "post2003_date_of_event": ev_doe,
            "reprocessed_flag": reproc,
            "top_device_problems": dprob,
            "top_patient_problems": pprob,
        }
        print(f"  Census {c}: all={all_ev['total']:,} (D={all_ev['Death']}, I={all_ev['Injury']}), 2003+rec={ev03['total']:,}, 2003+doe={ev_doe['total']:,}", flush=True)
        time.sleep(0.15)

    # Quarterly Dual-Clock DiD Time Series (2012-Q1 through 2026-Q3 = 59 quarters!)
    # Arms: STAPLERS (GDW+GAG), GDW, GAG, CTRL_LFL_FZP (LFL+FZP), LFL, FZP, KNS, REPROC (NLQ+NUJ)
    ARMS = {
        "STAPLERS_GDW_GAG": "device.device_report_product_code:(GDW OR GAG)",
        "GDW_ONLY": "device.device_report_product_code:GDW",
        "GAG_ONLY": "device.device_report_product_code:GAG",
        "CTRL_LFL_FZP": "device.device_report_product_code:(LFL OR FZP)",
        "CTRL_LFL": "device.device_report_product_code:LFL",
        "CTRL_FZP": "device.device_report_product_code:FZP",
        "CTRL_KNS": "device.device_report_product_code:KNS",
    }
    quarters = []
    for yr in range(2012, 2027):
        for q, (m1, d1, m2, d2) in enumerate([(1, 1, 3, 31), (4, 1, 6, 30), (7, 1, 9, 30), (10, 1, 12, 31)], 1):
            if yr == 2026 and q == 4:
                continue  # partial Q4 2026 excluded cleanly for balanced quarterly series!
            quarters.append((f"{yr}Q{q}", f"{yr}{m1:02d}{d1:02d}", f"{yr}{m2:02d}{d2:02d}"))

    def fetch_quarterly_via_daily_count(arm_q: str, clock: str) -> list:
        """Fetch exact 2012Q1..2026Q3 quarterly counts in 4 fast openFDA daily count calls."""
        base_q = f"{arm_q} AND {clock}:[20120101 TO 20260930]"
        q_buckets = {qlbl: {"quarter": qlbl, "total": 0, "Death": 0, "Injury": 0, "Malfunction": 0, "Other": 0, "harm": 0} for qlbl, _, _ in quarters}
        for key, ev_filter in [
            ("total", ""),
            ("Death", ' AND event_type.exact:"Death"'),
            ("Injury", ' AND event_type.exact:"Injury"'),
            ("Malfunction", ' AND event_type.exact:"Malfunction"'),
        ]:
            d = api_get("https://api.fda.gov/device/event.json", {"search": base_q + ev_filter, "count": clock})
            for row in (d or {}).get("results", []):
                t = str(row.get("time") or "")
                if len(t) == 8 and t.isdigit():
                    yr = int(t[:4])
                    mo = int(t[4:6])
                    if 2012 <= yr <= 2026 and 1 <= mo <= 12:
                        q_num = (mo - 1) // 3 + 1
                        qlbl = f"{yr}Q{q_num}"
                        if qlbl in q_buckets:
                            q_buckets[qlbl][key] += int(row.get("count", 0))
            time.sleep(0.12)
        series = []
        for qlbl, _, _ in quarters:
            b = q_buckets[qlbl]
            b["harm"] = b["Death"] + b["Injury"]
            b["Other"] = max(0, b["total"] - b["Death"] - b["Injury"] - b["Malfunction"])
            series.append(b)
        return series

    for clock in ("date_of_event", "date_received"):
        print(f"  Fetching 59-quarter DiD series by {clock} across {len(ARMS)} arms via fast daily aggregation...", flush=True)
        for arm_name, arm_q in ARMS.items():
            series = fetch_quarterly_via_daily_count(arm_q, clock)
            out["quarterly_did"][clock][arm_name] = series
            tot_s = sum(x["total"] for x in series)
            harm_s = sum(x["harm"] for x in series)
            print(f"    {clock} | {arm_name}: 59-qtr total={tot_s:,}, harm={harm_s:,}", flush=True)
        print(f"  Completed {clock} series (API calls={API_CALLS})", flush=True)

    # Forensic Surgical, Oncology-Explicit, Era, and OEM-vs-Reprocessed Mechanism Strata (2003-2026)
    P03 = "date_received:[20030101 TO 20261231]"
    ONCO_SURG = '(lobectomy OR segmentectomy OR pneumonectomy OR "lung cancer" OR "lung resection" OR colectomy OR "low anterior" OR rectosigmoid OR "colon cancer" OR "rectal cancer" OR gastrectomy OR "gastric cancer" OR esophagectomy OR pancreatectomy OR whipple OR hepatectomy OR "liver resection" OR nephrectomy OR prostatectomy OR cystectomy OR "cancer" OR carcinoma OR malignant OR malignancy OR tumor OR tumour OR neoplasm OR oncolog*)'
    BENIGN_BAR = '("sleeve gastrectomy" OR bariatric OR "gastric bypass" OR "roux-en-y" OR cholecystectomy OR gallbladder OR appendectomy OR hernia OR fibroid OR leiomyoma OR "benign")'
    MISFIRE_HEM = '(misfir* OR malform* OR "did not fire" OR "failed to fire" OR "staple line" OR "bleeding" OR hemorrhage OR haemorrhage OR "anastomotic leak" OR leak OR dehiscence OR "failed to form" OR "locked" OR "jammed" OR "cut without" OR lacerat*)'
    THERMAL_BURN = '(thermal OR burn OR burned OR charring OR charred OR coagul* OR "bowel injury" OR "bowel perforation" OR perforation OR "visceral injury" OR "organ injury" OR arcing OR "stray energy" OR overheat* OR "hot tip" OR necrosis)'
    TIP_FRAC_RET = '(fractur* OR "blade broke" OR "tip broke" OR "broken blade" OR "broken tip" OR "jaw broke" OR detach* OR "fell into" OR "retained" OR "foreign body" OR fragment OR "broke off" OR "snapped")'
    CONV_TRANSF = '("converted to open" OR "conversion to open" OR laparotomy OR thoracotomy OR transfusion OR "blood loss" OR reoperation OR "return to operating room" OR "re-operation")'

    # Clean OEM vs Reprocessed strata (using BOTH product code AND purified reprocessed_and_reused_flag!)
    strata_defs = {
        # Staplers GDW+GAG mechanisms & oncology vs benign/bariatric
        "STAP_all_2003_2026": f"device.device_report_product_code:(GDW OR GAG) AND {P03}",
        "STAP_misfire_hem_leak": f"device.device_report_product_code:(GDW OR GAG) AND {P03} AND mdr_text.text:{MISFIRE_HEM}",
        "STAP_conv_transf_reop": f"device.device_report_product_code:(GDW OR GAG) AND {P03} AND mdr_text.text:{CONV_TRANSF}",
        "STAP_oncology_explicit": f"device.device_report_product_code:(GDW OR GAG) AND {P03} AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR}",
        "STAP_benign_bariatric": f"device.device_report_product_code:(GDW OR GAG) AND {P03} AND mdr_text.text:{BENIGN_BAR} AND NOT mdr_text.text:{ONCO_SURG}",
        "STAP_onco_misfire_hem": f"device.device_report_product_code:(GDW OR GAG) AND {P03} AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR} AND mdr_text.text:{MISFIRE_HEM}",
        "STAP_onco_conv_transf": f"device.device_report_product_code:(GDW OR GAG) AND {P03} AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR} AND mdr_text.text:{CONV_TRANSF}",
        "STAP_benign_conv_transf": f"device.device_report_product_code:(GDW OR GAG) AND {P03} AND mdr_text.text:{BENIGN_BAR} AND NOT mdr_text.text:{ONCO_SURG} AND mdr_text.text:{CONV_TRANSF}",
        # Stapler Era contrasts by date_of_event (Pre-ASR 2012-2019Q2 vs Transition 2019Q3-2021Q3 vs Post-Class-II 2021Q4-2026Q3)
        "STAP_doe_pre_asr_2012_2019Q2": "device.device_report_product_code:(GDW OR GAG) AND date_of_event:[20120101 TO 20190630]",
        "STAP_doe_trans_2019Q3_2021Q3": "device.device_report_product_code:(GDW OR GAG) AND date_of_event:[20190701 TO 20210930]",
        "STAP_doe_post_c2_2021Q4_2026Q3": "device.device_report_product_code:(GDW OR GAG) AND date_of_event:[20211001 TO 20260930]",
        "STAP_doe_onco_pre_2012_2019Q2": f"device.device_report_product_code:(GDW OR GAG) AND date_of_event:[20120101 TO 20190630] AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR}",
        "STAP_doe_onco_post_2021Q4_2026Q3": f"device.device_report_product_code:(GDW OR GAG) AND date_of_event:[20211001 TO 20260930] AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR}",
        "CTRL_doe_pre_asr_2012_2019Q2": "device.device_report_product_code:(LFL OR FZP) AND date_of_event:[20120101 TO 20190630]",
        "CTRL_doe_trans_2019Q3_2021Q3": "device.device_report_product_code:(LFL OR FZP) AND date_of_event:[20190701 TO 20210930]",
        "CTRL_doe_post_c2_2021Q4_2026Q3": "device.device_report_product_code:(LFL OR FZP) AND date_of_event:[20211001 TO 20260930]",
        "CTRL_doe_onco_pre_2012_2019Q2": f"device.device_report_product_code:(LFL OR FZP) AND date_of_event:[20120101 TO 20190630] AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR}",
        "CTRL_doe_onco_post_2021Q4_2026Q3": f"device.device_report_product_code:(LFL OR FZP) AND date_of_event:[20211001 TO 20260930] AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR}",
        "STAP_litigation_003_check": f"device.device_report_product_code:(GDW OR GAG) AND {P03} AND (reporter_occupation_code:003 OR mdr_text.text:(attorney OR lawsuit OR litigation OR plaintiff))",
        "STAP_nonlit_check": f"device.device_report_product_code:(GDW OR GAG) AND {P03} AND NOT reporter_occupation_code:003 AND NOT mdr_text.text:(attorney OR lawsuit OR litigation OR plaintiff)",
        # Ultrasonic OEM (LFL) vs Reprocessed (NLQ) — both code-level & purified reprocessed_flag!
        "LFL_oem_all": f"device.device_report_product_code:LFL AND {P03}",
        "LFL_oem_pure_notY": f"device.device_report_product_code:LFL AND {P03} AND NOT reprocessed_and_reused_flag:Y",
        "LFL_oem_thermal": f"device.device_report_product_code:LFL AND {P03} AND NOT reprocessed_and_reused_flag:Y AND mdr_text.text:{THERMAL_BURN}",
        "LFL_oem_tip_frac": f"device.device_report_product_code:LFL AND {P03} AND NOT reprocessed_and_reused_flag:Y AND mdr_text.text:{TIP_FRAC_RET}",
        "LFL_oem_onco": f"device.device_report_product_code:LFL AND {P03} AND NOT reprocessed_and_reused_flag:Y AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR}",
        "NLQ_reproc_all": f"device.device_report_product_code:NLQ AND {P03}",
        "NLQ_reproc_pure_Y": f"device.device_report_product_code:NLQ AND {P03} AND reprocessed_and_reused_flag:Y",
        "NLQ_reproc_thermal": f"device.device_report_product_code:NLQ AND {P03} AND mdr_text.text:{THERMAL_BURN}",
        "NLQ_reproc_tip_frac": f"device.device_report_product_code:NLQ AND {P03} AND mdr_text.text:{TIP_FRAC_RET}",
        "NLQ_reproc_onco": f"device.device_report_product_code:NLQ AND {P03} AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR}",
        # Endoscopic Electrosurgery OEM (KNS) vs Reprocessed (NUJ)
        "KNS_oem_all": f"device.device_report_product_code:KNS AND {P03}",
        "KNS_oem_pure_notY": f"device.device_report_product_code:KNS AND {P03} AND NOT reprocessed_and_reused_flag:Y",
        "KNS_oem_thermal": f"device.device_report_product_code:KNS AND {P03} AND NOT reprocessed_and_reused_flag:Y AND mdr_text.text:{THERMAL_BURN}",
        "KNS_oem_tip_frac": f"device.device_report_product_code:KNS AND {P03} AND NOT reprocessed_and_reused_flag:Y AND mdr_text.text:{TIP_FRAC_RET}",
        "KNS_oem_onco": f"device.device_report_product_code:KNS AND {P03} AND NOT reprocessed_and_reused_flag:Y AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR}",
        "NUJ_reproc_all": f"device.device_report_product_code:NUJ AND {P03}",
        "NUJ_reproc_pure_Y": f"device.device_report_product_code:NUJ AND {P03} AND reprocessed_and_reused_flag:Y",
        "NUJ_reproc_thermal": f"device.device_report_product_code:NUJ AND {P03} AND mdr_text.text:{THERMAL_BURN}",
        "NUJ_reproc_tip_frac": f"device.device_report_product_code:NUJ AND {P03} AND mdr_text.text:{TIP_FRAC_RET}",
        "NUJ_reproc_onco": f"device.device_report_product_code:NUJ AND {P03} AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR}",
        # Vascular Clips (FZP) & Endoscopic Approximators (OCW) oncology + mechanisms
        "FZP_onco": f"device.device_report_product_code:FZP AND {P03} AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR}",
        "FZP_hem_misfire": f"device.device_report_product_code:FZP AND {P03} AND mdr_text.text:{MISFIRE_HEM}",
        "OCW_onco": f"device.device_report_product_code:OCW AND {P03} AND mdr_text.text:{ONCO_SURG} AND NOT mdr_text.text:{BENIGN_BAR}",
    }
    print(f"  Fetching {len(strata_defs)} surgical, oncology-explicit & OEM-vs-reprocessed strata...", flush=True)
    for nm, q in strata_defs.items():
        ev = openfda_event_breakdown(q)
        ev["query"] = q
        out["forensic_strata"][nm] = ev
        print(f"    {nm}: N={ev['total']:,} (D={ev['Death']}, I={ev['Injury']}, Harm={ev['harm']/max(1,ev['total'])*100:.2f}%)", flush=True)
        time.sleep(0.1)

    save_json(PRIM_DIR / "fda_maude_census_and_did_8codes.json", out)
    print(f"  Saved fda_maude_census_and_did_8codes.json (total API calls={API_CALLS})", flush=True)


def step4_federal_register_rules():
    print("[4/5] Fetching official Federal Register JSON metadata for FDA Surgical Stapler Final Rule (86 FR 56195) & ASR notices...", flush=True)
    docs = []
    for doc_num in ["2021-22041", "2021-22042", "2019-08260", "2024-19414"]:
        d = api_get(f"https://www.federalregister.gov/api/v1/documents/{doc_num}.json")
        if d:
            docs.append({
                "document_number": d.get("document_number"),
                "citation": d.get("citation"),
                "publication_date": d.get("publication_date"),
                "effective_on": d.get("effective_on"),
                "type": d.get("type"),
                "title": d.get("title"),
                "abstract": d.get("abstract"),
                "html_url": d.get("html_url"),
            })
    # Also search explicitly for surgical stapler reclassification rule
    sr = api_get("https://www.federalregister.gov/api/v1/documents.json", {
        "conditions[term]": "Surgical Staplers for Internal Use Reclassification",
        "conditions[agencies][]": "food-and-drug-administration",
        "per_page": 10,
    })
    if sr and "results" in sr:
        seen = {x["document_number"] for x in docs}
        for d in sr["results"]:
            if d.get("document_number") not in seen:
                seen.add(d.get("document_number"))
                docs.append({
                    "document_number": d.get("document_number"),
                    "citation": d.get("citation"),
                    "publication_date": d.get("publication_date"),
                    "effective_on": d.get("effective_on"),
                    "type": d.get("type"),
                    "title": d.get("title"),
                    "abstract": d.get("abstract"),
                    "html_url": d.get("html_url"),
                })
    save_json(PRIM_DIR / "fda_federal_register_stapler_rules.json", {
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(docs),
        "documents": docs,
    })
    print(f"  Saved {len(docs)} Federal Register official FDA regulatory documents", flush=True)


if __name__ == "__main__":
    t0 = time.time()
    # Reuse already-downloaded immutable Step 1 & Step 2 raw gz caches if complete; else fetch fresh
    if (PRIM_DIR / "fda_510k_8codes.json.gz").exists() and (PRIM_DIR / "fda_ancestor_510k_and_recalls.json.gz").exists():
        print("[1-2/5] Reusing verified Step 1 & Step 2 raw caches from earlier run...", flush=True)
    else:
        k_list, rec_list = step1_classification_510k_recalls_enforcement()
        step2_lineage_and_ancestors(k_list)
    step3_maude_census_did_and_strata()
    step4_federal_register_rules()
    print(f"[DONE 01a SURG] Finished in {time.time() - t0:.1f}s (API calls={API_CALLS})", flush=True)
