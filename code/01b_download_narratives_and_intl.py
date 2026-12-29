#!/usr/bin/env python3
"""
Stage 1B: Stratified Real Case-Level MAUDE Narratives (8 Disjoint Codes, limit=200 batches),
UK MHRA Field Safety Notices (GOV.UK Search & Content APIs), Health Canada Medical Device
Recalls (category:144), and Cryptographic SHA-256 Sealing — Surgical Device Vigilance Audit (SURG).
"""
import gzip
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BASE_DIR / "_WORK" / "01_raw_data"
PRIM_DIR = RAW_DIR / "primary"
VAL_DIR = RAW_DIR / "validation"
VER_DIR = BASE_DIR / "_WORK" / "06_verification"
PRIM_DIR.mkdir(parents=True, exist_ok=True)
VAL_DIR.mkdir(parents=True, exist_ok=True)
VER_DIR.mkdir(parents=True, exist_ok=True)

CODES_8 = ["GDW", "GAG", "LFL", "NLQ", "NUJ", "KNS", "FZP", "OCW"]
S = requests.Session()
S.headers.update({"User-Agent": "AcademicSurgicalSafetyAudit/1.0 (PanCancer-SURG)"})


def get_json(url: str, params: dict = None, timeout: int = 35):
    for att in range(5):
        try:
            r = S.get(url, params=params, timeout=timeout)
            if r.status_code == 404:
                return None
            if r.status_code == 429:
                time.sleep(2.5 * (att + 1))
                continue
            r.raise_for_status()
            return r.json()
        except Exception as e:
            if att == 4:
                print(f"  [WARN] Failed {url}: {e}", flush=True)
                return None
            time.sleep(1.5 * (att + 1))
    return None


def extract_narrative_record(raw: dict, tag: str) -> dict:
    devs = raw.get("device") or []
    d0 = devs[0] if devs else {}
    pats = raw.get("patient") or []
    pprobs = []
    for p in pats:
        for pp in (p.get("patient_problems") or []):
            if pp:
                pprobs.append(str(pp))
    dprobs = [str(dp) for dp in (raw.get("product_problems") or raw.get("device_problem") or d0.get("device_problem") or []) if dp]
    texts = []
    for t in (raw.get("mdr_text") or []):
        tt = (t.get("text_type_code") or "").strip()
        tx = (t.get("text") or "").strip()
        if tx:
            texts.append(f"{tt}: {tx}" if tt else tx)
    return {
        "mdr_report_key": str(raw.get("mdr_report_key") or ""),
        "product_code": (d0.get("device_report_product_code") or "").strip().upper(),
        "date_received": str(raw.get("date_received") or ""),
        "date_of_event": str(raw.get("date_of_event") or ""),
        "event_type": str(raw.get("event_type") or ""),
        "brand_name": str(d0.get("brand_name") or ""),
        "generic_name": str(d0.get("generic_name") or ""),
        "manufacturer": str(d0.get("manufacturer_d_name") or raw.get("manufacturer_name") or ""),
        "reprocessed_and_reused_flag": str(raw.get("reprocessed_and_reused_flag") or ""),
        "reporter_occupation_code": str(raw.get("reporter_occupation_code") or ""),
        "device_problems": sorted(set(dprobs)),
        "patient_problems": sorted(set(pprobs)),
        "mdr_text": " || ".join(texts),
        "stratum_tag": tag,
    }


def step1_download_narratives():
    print("[1/3] Downloading stratified real MAUDE narratives across all 8 surgical codes (limit=200 batches)...", flush=True)
    # 200-record slices across Malfunction & Injury/Death in recent & historical eras for every code!
    slices = []
    for c in CODES_8:
        slices.append((f"{c}_malf_2020_2026", f'device.device_report_product_code:{c} AND event_type:"Malfunction" AND date_received:[20200101 TO 20261231]', 400))
        slices.append((f"{c}_harm_2020_2026", f'device.device_report_product_code:{c} AND event_type:("Injury" OR "Death") AND date_received:[20200101 TO 20261231]', 400))
        slices.append((f"{c}_malf_2014_2019", f'device.device_report_product_code:{c} AND event_type:"Malfunction" AND date_received:[20140101 TO 20191231]', 200))
        slices.append((f"{c}_harm_2014_2019", f'device.device_report_product_code:{c} AND event_type:("Injury" OR "Death") AND date_received:[20140101 TO 20191231]', 200))

    # Extra oncology-explicit slices for staplers & energy
    onco_kw = '(lobectomy OR colectomy OR gastrectomy OR pancreatectomy OR hepatectomy OR cancer OR carcinoma)'
    for c in ["GDW", "GAG", "LFL", "KNS"]:
        slices.append((f"{c}_onco_2018_2026", f'device.device_report_product_code:{c} AND date_received:[20180101 TO 20261231] AND mdr_text.text:{onco_kw}', 400))

    dedup = {}
    for tag, q, target_n in slices:
        got = 0
        for skip in range(0, target_n, 200):
            d = get_json("https://api.fda.gov/device/event.json", {"search": q, "limit": 200, "skip": skip})
            if not d or "results" not in d:
                break
            batch = d["results"]
            for raw in batch:
                rec = extract_narrative_record(raw, tag)
                k = rec["mdr_report_key"]
                if k:
                    if k not in dedup:
                        rec["stratum_tags"] = [tag]
                        dedup[k] = rec
                    elif tag not in dedup[k]["stratum_tags"]:
                        dedup[k]["stratum_tags"].append(tag)
            got += len(batch)
            if len(batch) < 200:
                break
            time.sleep(0.18)
        print(f"  Slice {tag}: fetched={got}, total_unique={len(dedup):,}", flush=True)

    out_path = PRIM_DIR / "fda_maude_narratives_8codes.json.gz"
    with gzip.open(out_path, "wt", encoding="utf-8") as f:
        json.dump({
            "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "unique_narratives_n": len(dedup),
            "results": list(dedup.values()),
        }, f, ensure_ascii=False)
    print(f"  Saved {out_path.name}: {len(dedup):,} deduplicated real narratives", flush=True)


def classify_surg_family(txt: str) -> str:
    t = txt.lower()
    # Guard against non-surgical false positives (Contour diabetes strips/app, body contouring, MRI, consumer tools, food/vehicle recalls)
    if any(ex in t for ex in ["blood glucose", "diabetes app", "body contouring", "airis vento", "brad nailer", "motorhome", "vehicle recall", "food recall", "apricot kernel", "holy basil", "vacutainer", "alaris", "alinity", "trephine"]):
        return ""
    if any(x in t for x in ["reprocessed", "stryker sustainability", "sterilmed", "renewal", "innovative health", "vanguard"]) and any(x in t for x in ["harmonic", "ultrasonic", "sonicision", "ligasure", "enseal", "electrosurg", "laparoscopic"]):
        return "Reprocessed_Energy"
    if any(x in t for x in ["echelon", "endo gia", "signia", "tri-staple", "proximate", "contour curved cutter", "dst series", "eea ", "circular stapler", "linear stapler", "surgical stapler", "stapling", "reload", "staple cartridge", "powered stapler"]):
        return "Surgical_Stapler_GDW_GAG"
    if any(x in t for x in ["harmonic", "sonicision", "thunderbeat", "ultrasonic shear", "ultrasonic scalpel", "ultrasonic surgical", "lotus ultrasonic"]):
        return "Ultrasonic_LFL"
    if any(x in t for x in ["hem-o-lok", "ligaclip", "endo clip", "clip applier", "ligation clip", "vascular clip", "titanium clip", "challenger clip", "horizon clip"]):
        return "Vascular_Clip_FZP_OCW"
    if any(x in t for x in ["ligasure", "enseal", "force triad", "valleylab", "endoscopic electrosurg", "laparoscopic electrosurg", "bipolar forceps", "vessel sealer", "pk technology", "voyant", "caiman"]):
        return "Endoscopic_Energy_KNS"
    return ""


def step2_uk_mhra_fsns():
    print("[2/3] Downloading strict UK MHRA Field Safety Notices via GOV.UK Search & Content APIs...", flush=True)
    queries = [
        "surgical stapler", "echelon stapler", "endo gia", "signia stapler",
        "harmonic shears", "sonicision", "thunderbeat",
        "ligasure", "enseal", "hem-o-lok", "ligaclip", "clip applier",
        "reprocessed laparoscopic", "reprocessed ultrasonic",
    ]
    cand_paths = {}
    for q in queries:
        d = get_json("https://www.gov.uk/api/search.json", {
            "q": q,
            "filter_document_type": ["medical_safety_alert", "drug_safety_update", "guidance"],
            "count": 50,
        })
        if not d:
            continue
        for r in d.get("results", []):
            link = r.get("link") or ""
            tit = r.get("title") or ""
            if not link:
                continue
            if any(x in link for x in ["field-safety-notices", "medical-device-alerts", "drug-device-alerts"]):
                cand_paths[link] = {
                    "link": link,
                    "title": tit,
                    "public_timestamp": r.get("public_timestamp") or "",
                }
        time.sleep(0.15)
    print(f"  UK MHRA candidate alert pages: {len(cand_paths)}", flush=True)

    fsn_entries = []
    seen_entry = set()
    for link, meta in sorted(cand_paths.items()):
        c_doc = get_json(f"https://www.gov.uk/api/content{link}")
        if not c_doc:
            continue
        body = c_doc.get("details", {}).get("body", "")
        if isinstance(body, list):
            body = " ".join(str(x) for x in body)
        pub_dt = (c_doc.get("first_published_at") or c_doc.get("public_updated_at") or meta["public_timestamp"] or "")[:10]
        doc_tit = c_doc.get("title") or meta["title"]

        # Parse individual table rows / paragraphs for monthly FSN digests OR standalone alerts
        if "field-safety-notices" in link:
            # Strip HTML tags cleanly preserving cell pipes
            txt = re.sub(r"</t[dh]>", " | ", body)
            txt = re.sub(r"</tr>", "\n", txt)
            txt = re.sub(r"<[^>]+>", " ", txt)
            txt = re.sub(r"[ \t]+", " ", txt)
            for line in txt.splitlines():
                ln = line.strip()
                if len(ln) < 25:
                    continue
                fam = classify_surg_family(ln)
                if not fam:
                    continue
                # Extract MHRA ref if present
                m_ref = re.search(r"(20\d{2}/\d+/\d+/\d+/\d+|\b\d{7,9}\b)", ln)
                ref_id = m_ref.group(1) if m_ref else f"MHRA-{hashlib.md5(ln.encode()).hexdigest()[:10]}"
                ek = f"{pub_dt}|{ref_id}|{ln[:60]}"
                if ek not in seen_entry:
                    seen_entry.add(ek)
                    fsn_entries.append({
                        "mhra_ref": ref_id,
                        "pub_date": pub_dt,
                        "doc_title": doc_tit,
                        "url": f"https://www.gov.uk{link}",
                        "device_family": fam,
                        "excerpt": ln[:360],
                    })
        else:
            plain = re.sub(r"<[^>]+>", " ", body)
            plain = re.sub(r"\s+", " ", plain).strip()
            fam = classify_surg_family(doc_tit + " " + plain[:800])
            if fam:
                ek = f"{pub_dt}|{link}"
                if ek not in seen_entry:
                    seen_entry.add(ek)
                    fsn_entries.append({
                        "mhra_ref": link.rsplit("/", 1)[-1],
                        "pub_date": pub_dt,
                        "doc_title": doc_tit,
                        "url": f"https://www.gov.uk{link}",
                        "device_family": fam,
                        "excerpt": (doc_tit + " | " + plain)[:360],
                    })
        time.sleep(0.12)

    out_uk = VAL_DIR / "uk_mhra_surgical_fsns.json"
    out_uk.write_text(json.dumps({
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "candidate_docs_scanned": len(cand_paths),
        "strict_mhra_entries_n": len(fsn_entries),
        "fsn_entries": fsn_entries,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  Saved {out_uk.name}: {len(fsn_entries)} strict UK MHRA surgical stapler/energy/clip FSNs", flush=True)


def step3_health_canada_recalls():
    print("[3/3] Downloading strict Health Canada category:144 medical-device recalls...", flush=True)
    terms = [
        "echelon stapler", "endo gia", "signia stapler", "surgical stapler", "circular stapler",
        "harmonic", "sonicision", "thunderbeat", "ligasure", "enseal",
        "hem-o-lok", "ligaclip", "clip applier", "reprocessed",
    ]
    cand_urls = {}
    for q in terms:
        for page in range(0, 3):
            url = "https://recalls-rappels.canada.ca/en/search/site"
            try:
                r = S.get(url, params={"search_api_fulltext": q, "f[0]": "category:144", "page": page}, timeout=25)
                if r.status_code != 200:
                    break
                html = r.text
                links = re.findall(r'href="(/en/alert-recall/[^"]+)"', html)
                if not links:
                    break
                for lk in links:
                    cand_urls[f"https://recalls-rappels.canada.ca{lk}"] = q
            except Exception:
                break
            time.sleep(0.2)
    print(f"  Health Canada candidate alert URLs: {len(cand_urls)}", flush=True)

    records = []
    for u in sorted(cand_urls.keys()):
        try:
            r = S.get(u, timeout=25)
            if r.status_code != 200:
                continue
            html = r.text
            m_tit = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I)
            tit = re.sub(r"<[^>]+>", "", m_tit.group(1)).strip() if m_tit else u.rsplit("/", 1)[-1]
            tit = re.sub(r"\s+", " ", tit)
            plain = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", html, flags=re.S | re.I)
            plain = re.sub(r"\s+", " ", plain).strip()
            fam = classify_surg_family(tit + " " + plain[:1200])
            if not fam:
                continue
            # Exclude non-medical recalls (Vehicle, Food, Consumer products)
            if any(k in plain for k in ("Vehicle recall", "Food recall", "Consumer product recall")) or "medical device" not in plain.lower():
                continue
            # Strictly extract original Posting date / Original published date / dcterms.issued (NEVER Last updated!)
            m_post = re.search(r"Posting date:\s*([A-Za-z]+ \d{1,2}, 20\d{2}|20\d{2}-\d{2}-\d{2})", plain, re.I)
            m_orig = re.search(r"Original published date:\s*(20\d{2}-\d{2}-\d{2}|[A-Za-z]+ \d{1,2}, 20\d{2})", plain, re.I)
            m_iss = re.search(r'<meta name="dcterms\.issued" content="(20\d{2}-\d{2}-\d{2})"', html, re.I)
            dt_s = ""
            for m_cand in (m_post, m_orig, m_iss):
                if m_cand:
                    raw_d = m_cand.group(1).strip()
                    for fmt in ("%Y-%m-%d", "%B %d, %Y", "%b %d, %Y"):
                        try:
                            dt_s = datetime.strptime(raw_d, fmt).strftime("%Y-%m-%d")
                            break
                        except ValueError:
                            pass
                    if dt_s:
                        break
            m_start = re.search(r"(?:Starting date|Recall [Ss]tart [Dd]ate|Recall date)[:\s]+([A-Za-z]+ \d{1,2}, 20\d{2}|20\d{2}-\d{2}-\d{2})", plain)
            start_s = ""
            if m_start:
                for fmt in ("%Y-%m-%d", "%B %d, %Y", "%b %d, %Y"):
                    try:
                        start_s = datetime.strptime(m_start.group(1).strip(), fmt).strftime("%Y-%m-%d")
                        break
                    except ValueError:
                        pass
            m_id = re.search(r"Identification number[^A-Z0-9]{0,15}([A-Z0-9\-]+)", plain, re.I)
            rec_id = m_id.group(1) if m_id else u.rsplit("/", 1)[-1]
            m_brand = re.search(r"Brand\(s\)\s+(.{2,80}?)(?:\s+Last updated|\s+Summary)", plain)
            m_comp = re.search(r"Companies\s+(.{2,100}?)(?:\s+Published by|\s+Audience)", plain)
            comp = (m_brand.group(1) if m_brand else "") or (m_comp.group(1) if m_comp else "")
            records.append({
                "identification_number": rec_id,
                "date": dt_s,
                "start_date": start_s,
                "company": comp.strip(),
                "title": tit,
                "url": u,
                "device_family": fam,
                "text_excerpt": plain[:1200],
            })
        except Exception:
            continue
        time.sleep(0.18)

    out_hc = VAL_DIR / "health_canada_surgical_recalls.json"
    out_hc.write_text(json.dumps({
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "candidate_urls_scanned": len(cand_urls),
        "confirmed_hc_records_n": len(records),
        "records": records,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  Saved {out_hc.name}: {len(records)} strict Health Canada surgical stapler/energy/clip recalls", flush=True)


def seal_sha256():
    files = sorted([p for p in RAW_DIR.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt"])
    lines = []
    manifest = {
        "article": "Surgical Device Vigilance Audit (SURG)",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_files": len(files),
        "files": [],
    }
    total_bytes = 0
    for fp in files:
        rel = str(fp.relative_to(RAW_DIR))
        b = fp.read_bytes()
        h = hashlib.sha256(b).hexdigest()
        total_bytes += len(b)
        lines.append(f"{h}  {rel}")
        manifest["files"].append({"relative_path": rel, "sha256": h, "size_bytes": len(b)})
    (RAW_DIR / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (VER_DIR / "raw_data_sha256.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[SHA-256 SEALED] {len(files)} raw files ({total_bytes/1e6:.2f} MB) locked in SHA256SUMS.txt & raw_data_sha256.json", flush=True)


if __name__ == "__main__":
    t0 = time.time()
    step1_download_narratives()
    step2_uk_mhra_fsns()
    step3_health_canada_recalls()
    seal_sha256()
    print(f"[DONE 01b SURG] Finished in {time.time() - t0:.1f}s", flush=True)
