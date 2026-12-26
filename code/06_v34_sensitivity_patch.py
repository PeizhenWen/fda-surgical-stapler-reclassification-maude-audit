#!/usr/bin/env python3
"""Article 58 (Drug Safety) v3.4 Critical Arbitration Patch & Publication OOXML Sanitizer.
Applies all accepted & balanced fixes for sensitivity findings A58-01..A58-16 across:
  - Manuscript.docx (Master + Submit with <w:lnNumType> ONLY diff)
  - Supplementary_Material.docx (Master) == Electronic_Supplementary_Material.docx (Submit)
  - Cover_Letter.docx (Master == Submit)
  - Title_Page.docx (Submit)
  - STROBE_RECORD_GRRAS_Checklists.docx (Master == Submit)
Then applies strict zip-wide pure-black #000000 Times New Roman OOXML sanitization
(0 stylesWithEffects.xml, 0 non-TNR rFonts, 0 *theme* attrs, 0 <w:shd>/<w:highlight>).
"""
from __future__ import annotations
import copy, hashlib, io, json, pathlib, re, shutil, zipfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(str(Path(__file__).resolve().parents[1]))
SNAP = ROOT / "_ARCHIVE/_v4.0_Astra_20261226"
MASTER = ROOT / "manuscript"
SUBMIT = ROOT / "_WORK/submit_Drug_Safety_20261225"

# Snapshot Title_Page.docx into SNAP if not already saved there (for idempotency)
if not (SNAP / "Title_Page.docx").exists() and (SUBMIT / "Title_Page.docx").exists():
    shutil.copy2(SUBMIT / "Title_Page.docx", SNAP / "Title_Page.docx")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"
NS = {"w": W_NS}

# Register standard OOXML namespaces cleanly so ET preserves prefixes
NAMESPACES = {
    "wpc": "http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas",
    "cx": "http://schemas.microsoft.com/office/drawing/2014/chartex",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "o": "urn:schemas-microsoft-com:office:office",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "v": "urn:schemas-microsoft-com:vml",
    "wp14": "http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "w10": "urn:schemas-microsoft-com:office:word",
    "w": W_NS,
    "w14": "http://schemas.microsoft.com/office/word/2010/wordprocessingml",
    "w15": "http://schemas.microsoft.com/office/word/2012/wordprocessingml",
    "wpg": "http://schemas.microsoft.com/office/word/2010/wordprocessingGroup",
    "wpi": "http://schemas.microsoft.com/office/word/2010/wordprocessingInk",
    "wne": "http://schemas.microsoft.com/office/word/2006/wordml",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "a14": "http://schemas.microsoft.com/office/drawing/2010/main",
    "mo": "http://schemas.microsoft.com/office/mac/office/2008/main",
    "mv": "urn:schemas-microsoft-com:mac:vml",
}
for pref, uri in NAMESPACES.items():
    ET.register_namespace(pref, uri)

NEW_TITLE = (
    "Post-Market Reporting After FDA Surgical Stapler Reclassification, "
    "Reprocessed Energy-Device Safety Signals, and Tri-National Recall Timing (2003–2026)"
)


def wtag(name: str) -> str:
    return f"{{{W_NS}}}{name}"


def p_text(p: ET.Element) -> str:
    return "".join(t.text or "" for t in p.findall(".//w:t", NS))


def set_p_runs(p: ET.Element, segments: list[tuple[str, dict | None]], template_rpr: ET.Element | None = None):
    """Replace all <w:r> children of paragraph p with clean runs built from template_rpr."""
    existing_runs = list(p.findall("w:r", NS))
    if template_rpr is None and existing_runs:
        tr = existing_runs[0].find("w:rPr", NS)
        if tr is not None:
            template_rpr = copy.deepcopy(tr)
    # Remove existing runs (and hyperlinks if any) while preserving pPr
    for child in list(p):
        if child.tag in (wtag("r"), wtag("hyperlink"), wtag("bookmarkStart"), wtag("bookmarkEnd")):
            p.remove(child)
    for text, opts in segments:
        r = ET.SubElement(p, wtag("r"))
        rpr = copy.deepcopy(template_rpr) if template_rpr is not None else ET.Element(wtag("rPr"))
        # Apply opts: bold, italic, sup, sz
        if opts:
            if "bold" in opts:
                for b in list(rpr.findall(wtag("b"))): rpr.remove(b)
                if opts["bold"]:
                    ET.SubElement(rpr, wtag("b"))
                else:
                    el = ET.SubElement(rpr, wtag("b")); el.set(wtag("val"), "0")
            if "italic" in opts:
                for it in list(rpr.findall(wtag("i"))): rpr.remove(it)
                if opts["italic"]:
                    ET.SubElement(rpr, wtag("i"))
                else:
                    el = ET.SubElement(rpr, wtag("i")); el.set(wtag("val"), "0")
            if "sup" in opts and opts["sup"]:
                va = rpr.find(wtag("vertAlign"))
                if va is None: va = ET.SubElement(rpr, wtag("vertAlign"))
                va.set(wtag("val"), "superscript")
            if "sz" in opts:
                for s in list(rpr.findall(wtag("sz"))) + list(rpr.findall(wtag("szCs"))): rpr.remove(s)
                s1 = ET.SubElement(rpr, wtag("sz")); s1.set(wtag("val"), str(opts["sz"]))
                s2 = ET.SubElement(rpr, wtag("szCs")); s2.set(wtag("val"), str(opts["sz"]))
        r.append(rpr)
        t = ET.SubElement(r, wtag("t"))
        if text.startswith(" ") or text.endswith(" ") or "  " in text:
            t.set(f"{{{XML_NS}}}space", "preserve")
        t.text = text


def set_p_plain(p: ET.Element, text: str):
    """Replace paragraph text preserving the first run's rPr."""
    set_p_runs(p, [(text, None)])


def set_p_lead_bold(p: ET.Element, lead: str, rest: str):
    """Set paragraph with bold lead-in (e.g. 'Introduction: ') and non-bold body, preserving font size."""
    runs = p.findall("w:r", NS)
    # Grab non-bold rPr if available, else first run's rPr
    base_rpr = None
    for r in runs:
        rpr = r.find("w:rPr", NS)
        if rpr is not None:
            b = rpr.find(wtag("b"))
            if b is None or b.get(wtag("val")) in ("0", "false"):
                base_rpr = copy.deepcopy(rpr)
                break
    if base_rpr is None and runs and runs[0].find("w:rPr", NS) is not None:
        base_rpr = copy.deepcopy(runs[0].find("w:rPr", NS))
    set_p_runs(p, [(lead, {"bold": True}), (rest, {"bold": False})], template_rpr=base_rpr)


def set_cell_text(tc: ET.Element, text: str):
    ps = tc.findall("w:p", NS)
    if not ps:
        return
    set_p_plain(ps[0], text)
    for extra in ps[1:]:
        tc.remove(extra)


def get_body_paras_and_tables(root: ET.Element):
    body = root.find("w:body", NS)
    paras, tbls = [], []
    for child in body:
        if child.tag == wtag("p"):
            paras.append(child)
        elif child.tag == wtag("tbl"):
            tbls.append(child)
    return body, paras, tbls


def sanitize_ooxml_bytes(docx_bytes: bytes) -> bytes:
    """Strict publication OOXML sanitizer:
    - Strip word/stylesWithEffects.xml (from zip, [Content_Types].xml, and all .rels)
    - Force ALL <w:rFonts> to Times New Roman, remove all *theme* attributes
    - Force ALL <w:color> to #000000, strip ALL <w:shd> and <w:highlight> across all word/*.xml
    """
    zin = zipfile.ZipFile(io.BytesIO(docx_bytes), "r")
    buf = io.BytesIO()
    zout = zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED)

    for item in zin.infolist():
        name = item.filename
        if name == "word/stylesWithEffects.xml":
            continue
        data = zin.read(name)

        if name == "[Content_Types].xml":
            txt = data.decode("utf-8")
            txt = re.sub(r"<Override[^>]*stylesWithEffects\.xml[^>]*/>", "", txt)
            data = txt.encode("utf-8")
        elif name.endswith(".rels"):
            txt = data.decode("utf-8")
            txt = re.sub(r"<Relationship[^>]*stylesWithEffects\.xml[^>]*/>", "", txt)
            data = txt.encode("utf-8")
        elif name.startswith("word/") and name.endswith(".xml"):
            if name == "word/fontTable.xml":
                # Keep fontTable valid without theme attributes or shd
                root = ET.fromstring(data)
                for el in root.iter():
                    for k in list(el.attrib.keys()):
                        if "theme" in k.lower():
                            del el.attrib[k]
                data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            else:
                root = ET.fromstring(data)
                # Remove <w:shd> and <w:highlight> everywhere
                for parent in root.iter():
                    for ch in list(parent):
                        ltag = ch.tag.split("}")[-1]
                        if ltag in ("shd", "highlight"):
                            parent.remove(ch)
                # Sanitize attributes across all remaining elements
                for el in root.iter():
                    ltag = el.tag.split("}")[-1]
                    for k in list(el.attrib.keys()):
                        lk = k.split("}")[-1]
                        if "theme" in lk.lower():
                            del el.attrib[k]
                    if ltag == "rFonts":
                        for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
                            k = wtag(attr)
                            if k in el.attrib or attr in ("ascii", "hAnsi", "cs", "eastAsia"):
                                el.set(k, "Times New Roman")
                    elif ltag == "color":
                        if wtag("val") in el.attrib:
                            el.set(wtag("val"), "000000")
                    elif ltag in ("top", "bottom", "left", "right", "insideH", "insideV", "bar", "between"):
                        # Borders: keep val="none"/"nil", set any non-black border color to 000000
                        cval = el.get(wtag("color"))
                        if cval and cval.lower() not in ("auto", "000000"):
                            el.set(wtag("color"), "000000")
                data = ET.tostring(root, encoding="utf-8", xml_declaration=True)

        zout.writestr(name, data)

    zout.close()
    zin.close()
    return buf.getvalue()


def patch_docx(src: pathlib.Path, transform_fn) -> bytes:
    with zipfile.ZipFile(src, "r") as zin:
        doc_xml = zin.read("word/document.xml")
        root = ET.fromstring(doc_xml)
        transform_fn(root)
        new_doc_xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                if item.filename == "word/document.xml":
                    zout.writestr(item.filename, new_doc_xml)
                else:
                    zout.writestr(item.filename, zin.read(item.filename))
    return sanitize_ooxml_bytes(buf.getvalue())


def add_line_numbers_only(master_docx_bytes: bytes) -> bytes:
    """Create Submit Manuscript.docx differing STRICTLY and ONLY by <w:lnNumType> inside word/document.xml."""
    with zipfile.ZipFile(io.BytesIO(master_docx_bytes), "r") as zin:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "word/document.xml":
                    txt = data.decode("utf-8")
                    # Insert <w:lnNumType w:countBy="1" w:restart="continuous"/> immediately inside each <w:sectPr>
                    # Place before </w:sectPr> (or right before <w:docGrid if present, matching valid CT_SectPr order!)
                    # Valid CT_SectPr order: pgSz, pgMar, paperSrc, pgBorders, lnNumType, pgNumType, cols, formProt, vAlign, noEndnote, titlePg, textDirection, bidi, rtlGutter, docGrid
                    def inject_ln(m):
                        inner = m.group(0)
                        if "lnNumType" in inner:
                            return inner
                        tag = '<w:lnNumType w:countBy="1" w:restart="continuous"/>'
                        for anchor in ("<w:pgNumType", "<w:cols", "<w:docGrid", "</w:sectPr>"):
                            pos = inner.find(anchor)
                            if pos != -1:
                                return inner[:pos] + tag + inner[pos:]
                        return inner
                    txt = re.sub(r"<w:sectPr\b[^>]*>.*?</w:sectPr>", inject_ln, txt, flags=re.S)
                    data = txt.encode("utf-8")
                zout.writestr(item.filename, data)
    return buf.getvalue()


# ==============================================================================
# 1. PATCH MANUSCRIPT.DOCX
# ==============================================================================
COUNTS = {}

def transform_manuscript(root: ET.Element):
    body, paras, tbls = get_body_paras_and_tables(root)
    assert len(paras) == 147 and len(tbls) == 2, f"Unexpected structure: {len(paras)} paras, {len(tbls)} tables"

    # [P000] Title (A58-11)
    set_p_plain(paras[0], NEW_TITLE)

    # [P013-P017] Structured Abstract (A58-01, A58-02, A58-04, A58-08, A58-09, A58-11, A58-13)
    abs_entries = [
        ("Introduction: ", "Apparent declines in reported stapler injuries can arise when confidential malfunctions enter public surveillance, while reprocessed energy-device hazards and international recall lags remain unquantified."),
        ("Objective: ", "To separate stapler reporting shifts from operative harm trends, compare reprocessed versus original-equipment manufacturer (OEM) energy devices, audit coded malfunctions for harm, and quantify recall timing."),
        ("Methods: ", "Across eight disjoint US Food and Drug Administration (FDA) surgical codes (314,665 post-2003 entries; 605 clearances; 546 recalls), we ran paired-quarter difference-in-differences (2019Q3–2026Q3), matched-window decomposition, purified energy contrasts, a 300-case audit, tri-national pairing, and 510(k) survival analysis."),
        ("Results: ", "Relative to comparators, post-2019 stapler harm-report share shifted −3.23 percentage points (pp) at 2021Q4 (P = 0.063), −4.90 pp at 2022Q3 (P = 0.0003), and −6.19 pp post-2023Q1 (95% CI −8.01 to −4.37, P < 0.0001; geometric harm ratio 0.802, P = 0.0075; null vs clips [P = 0.221] and receipt dates [P = 0.311]). Reclassified stapler malfunctions rose 25.0-fold and harm 8.0-fold while comparators fell 26.4%. Reprocessed ultrasonic shears had higher harm odds than OEM shears (12.51% vs 4.58%; OR 2.98; blade-fracture OR 10.89), whereas reprocessed electrosurgery had lower odds than OEM systems (13.88% vs 21.79%; OR 0.58; P < 0.0001). Concordant harm appeared in 8/192 sampled malfunctions (4.2%; 6/190 [3.2%] single-case). All 18 Canadian/UK alerts (16 FDA events) preceded US posting (median −33.0 days); 510(k) models were null."),
        ("Conclusion: ", "Stapler reclassification reshaped passive reporting without proving lower operative harm; ultrasonic reprocessing signals and earlier international alerts warrant targeted institutional audits and multi-agency surveillance feeds."),
    ]
    for idx, (lead, rest) in enumerate(abs_entries, start=13):
        set_p_lead_bold(paras[idx], lead, rest)

    abs_words = sum(len((lead + rest).split()) for lead, rest in abs_entries)
    assert abs_words <= 250, f"Abstract too long: {abs_words} words!"

    # [P019-P021] Key Points (A58-01, A58-04, A58-07, A58-09)
    kp_texts = [
        "•  Reclassifying internal surgical staplers expanded public malfunction visibility and shifted filings across FDA product codes, showing why passive adverse-event shares alone cannot prove reduced operative injury.",
        "•  Post-market signals for reprocessed single-use energy instruments vary by device modality: reprocessed ultrasonic shears show higher thermal-report share and blade-fracture harm odds than OEM shears, whereas reprocessed electrosurgery shows lower overall harm odds than OEM systems.",
        "•  Automated regulatory intake cross-checks of coded malfunctions and synchronized Canadian and UK recall feeds could improve earlier public safety signal detection for surgical instruments.",
    ]
    for idx, txt in enumerate(kp_texts, start=19):
        set_p_plain(paras[idx], txt)
    kp_words = sum(len(t.replace("•", "").split()) for t in kp_texts)
    assert kp_words <= 100, f"Key Points too long: {kp_words} words!"

    # [P024] Introduction para 2 (A58-03, A58-04)
    set_p_plain(
        paras[24],
        "Clinical oncology series consistently associate stapler misfiring, staple-line crossover, and firing count with anastomotic leakage, prolonged air leak, reoperation, and compromised survival [11–19]. Yet for nearly two decades, the US Food and Drug Administration (FDA) Alternative Summary Reporting (ASR) program permitted manufacturers to file routine stapler malfunctions privately rather than in the public Manufacturer and User Facility Device Experience (MAUDE) database [5, 7, 10]. Following safety investigations, the FDA proposed reclassifying internal surgical staplers on April 24, 2019 (84 FR 17116) and terminated confidential stapler ASR in June 2019. On October 8, 2021, the agency issued its Final Rule (86 FR 56195; Document 2021-22041) and Labeling Guidance (Document 2021-22042), elevating internal surgical staplers (product code GAG) from Class I exempt to Class II with mandatory 510(k) review, mechanical and tissue-thickness special controls, and a 180-day compliance transition ending April 6, 2022. However, no quasi-experimental difference-in-differences (DiD) evaluation has separated ASR reporting-clock unmasking from post-rule harm trajectories while accounting for shifts in filing distributions across implantable staples (GDW) and reclassified internal staplers (GAG)."
    )

    # [P025] Introduction para 3 (A58-11)
    set_p_plain(
        paras[25],
        "Concurrently, hospital cost containment and environmental sustainability initiatives have expanded third-party reprocessing of single-use ultrasonic shears and laparoscopic vessel sealers [20–34]. Experimental and clinical studies document lateral thermal spread, stray burns, retained biological debris, and tip wear [20–29], whereas sustainability and economic reviews emphasize waste and cost reductions [30–34]. Mechanism-specific post-market comparisons isolating OEM-coded devices without a positive reprocessing flag from reprocessed ultrasonic shears (LFL vs NLQ) and electrosurgery (KNS vs NUJ) remain limited, alongside unified audits of polymer ligating clips (FZP) [35–38] and endoscopic tissue-approximation devices (OCW). In parallel, prior 510(k) lineage studies have linked recalled predicates to subsequent recalls [39–45], yet whether predicate propagation persists within duopolistic surgical instrument markets—and how US FDA public recall posting compares with UK Medicines and Healthcare products Regulatory Agency (MHRA) and Health Canada disclosures—remains unquantified. We therefore conducted a 24-year tri-national device-vigilance audit across eight disjoint FDA product codes covering surgical instruments commonly used in minimally invasive surgery (2003–2026), addressing four pre-specified questions: reporting discontinuities after stapler reclassification, OEM-versus-reprocessed energy safety signals, coded-malfunction harm screening, and international recall posting latency, supplemented by time-anchored 510(k) predicate-chain survival modeling."
    )

    # [P028] Methods para 1 (A58-11; ESM Table S1 = 1st ESM table!)
    set_p_plain(
        paras[28],
        "This observational device-vigilance cohort and quasi-experimental regulatory audit adhered to STROBE [46] and RECORD [47] reporting standards, incorporated spontaneous-database transparency principles aligned with READUS-PV [48], and followed Guidelines for Reporting Reliability and Agreement Studies (GRRAS) and paradox-resistant agreement standards for narrative reliability [49–51]. The analytical protocol was locked before inferential modeling (Electronic Supplementary Material [ESM] Methods). Cohort selection operated at the FDA product-code level across devices commonly used in minimally invasive surgery (without restricting full-census extraction by operative approach, so open procedures using the same product codes remain included). To preserve mutual exclusivity from general monopolar electrosurgery, robotic systems, and unrelated hardware, we pre-specified eight disjoint FDA product codes (ESM Table S1): GDW (implantable staple cartridges and endoscopic linear/circular staplers), GAG (internal surgical staplers reclassified Class I to Class II), FZP (implantable vascular and ligating clips/appliers), OCW (endoscopic tissue approximators), LFL (OEM ultrasonic surgical instruments), NLQ (FDA-cleared third-party reprocessed ultrasonic instruments), KNS (OEM endoscopic electrosurgical units and accessories), and NUJ (reprocessed endoscopic electrosurgical accessories). Programmatic auditing confirmed zero code overlap against excluded general-electrosurgery codes (GEI, NAY, OLO)."
    )

    # [P029] Methods para 2 (A58-05, A58-11, A58-16; Refs [54, 55] = Beddoe-Rosendo & Aimer/Baldridge)
    set_p_plain(
        paras[29],
        "All primary and external validation archives (11 raw files, 9.88 MB) were retrieved directly from official public regulatory APIs on December 14, 2026 (extraction cutoff providing 75 days of filing lag beyond 2026Q3) and sealed with SHA-256 digests prior to analysis (ESM Methods). From openFDA (https://api.fda.gov/device/), we extracted official classification and Voluntary Malfunction Summary Reporting (VMSR) metadata, all 992 historical 510(k) clearances (605 post-2003), all 546 device recall records linked to enforcement severity (Class I–III), complete all-time and post-2003 per-code MAUDE censuses, daily-to-quarterly dual-clock series (2012Q1–2026Q3), 43 mechanism- and procedure-stratified queries, and 9,557 deduplicated narratives (9,552 primary-coded within the eight target codes). Federal Register milestones (Documents 2019-08260, 2021-22041, 2021-22042, and 2024-19414) were obtained via the Federal Register API. Multi-generation 510(k) predicate edges came from the open CC-BY-4.0 FDA 510(k) Summary PDF citation dataset (https://github.com/choiben314/510k-lineage; 141,040 verified edges), building on published predicate-lineage frameworks [44, 52, 53], with 100% (633/633) of external upstream ancestor clearances and recall histories resolved live via openFDA. In our December 14, 2026 retrieval, historical pre-June-2019 FDA ASR zip archives returned HTTP 401 access restrictions; accordingly, we evaluated ASR-era reporting signatures empirically within public openFDA trajectories. External international recall validation comprised 45 strict UK MHRA surgical Field Safety Notices (GOV.UK APIs) and 36 strict Health Canada Category 144 surgical device recalls [54, 55]."
    )

    # [P031] Methods DiD para 1 (A58-03, A58-04, A58-05, A58-16; Ref [56] = Bernal ITS tutorial)
    set_p_plain(
        paras[31],
        "Pre-policy inspection confirmed two design anchors (ESM Methods). First, ultrasonic shears (LFL) and vascular clips (FZP) showed no ASR-termination surge across 2019 (malfunction volume ratios 0.99 and 0.71, respectively), supporting LFL+FZP as concurrent surgical comparators (evaluated separately in single-comparator sensitivities). Second, annual internal-stapler malfunction filings rose 23.1-fold in GAG after 2021, motivating pooled GDW+GAG evaluation alongside GDW-only and GAG-only decompositions. Following interrupted time-series evaluation principles [56], we constructed 59-quarter panels (2012Q1–2026Q3, excluding incomplete 2026Q4) indexed separately by clinical event occurrence date (primary clinical clock) and FDA receipt date (reporting-clock audit). Because pre-June-2019 ASR confidentiality artificially inflated baseline stapler harm shares and violated full-series parallel trends, primary post-ASR inference was anchored within 2019Q3–2026Q3 (29 quarters) across three prespecified cutpoints: the documented October 8, 2021 Final Rule publication milestone of 86 FR 56195 (2021Q4, immediate regulatory contrast), the first complete quarter after the 180-day compliance period ending April 6, 2022 (2022Q3, post-transition contrast), and a prespecified delayed analytical post-inventory window (2023Q1–2026Q3, primary operational-lag contrast for matched-window decomposition). Notably, the two delayed baselines include quarters following rule publication."
    )

    # [P032] Methods DiD para 2 (A58-02, A58-05)
    set_p_plain(
        paras[32],
        "To avoid artificial cross-arm lag adjacency in stacked time series, primary post-ASR inference used contemporaneously paired 29-quarter calendar difference series (stapler minus comparator per calendar quarter) fitted with Newey–West heteroskedasticity- and autocorrelation-consistent (HAC) lag-4 standard errors and finite-sample t-distributions (df = 27), alongside legacy stacked 58-row panel HAC sensitivities, event-weighted binomial-logit DiD odds ratios, differential pre-trend interaction tests, and matched common-window (2019Q3–2022Q4 [14 quarters] vs 2023Q1–2026Q3 [15 quarters]) geometric harm- and malfunction-count change ratios (exponentiated paired-quarter log-count DiD coefficients; ESM Methods). Additional sensitivity analyses evaluated late-quarter reporting-delay truncation (excluding 2026Q3 and 2026Q2–2026Q3), 2019 washout, single-comparator arms (LFL, FZP, KNS), oncology-explicit versus benign/bariatric subgroups, and attorney-filing confounding (occupation code 003)."
    )

    # [P034] Methods Energy (A58-06, A58-12)
    set_p_plain(
        paras[34],
        "Purified overall OEM-versus-reprocessed comparisons defined OEM comparators as OEM-coded reports without a positive reprocessing flag (non-flag-Y LFL n = 64,543; non-flag-Y KNS n = 16,263—noting that non-flag-Y status reflects absence of a positive FDA reprocessing flag rather than independent manufacturing verification), contrasted against reports carrying positive FDA reprocessed-and-reused confirmation (flag Y) inside NLQ (n = 1,111) and NUJ (n = 886). To preserve complete failure-mode ascertainment from openFDA text queries, mechanism-specific thermal and blade/tip-fracture sub-queries compared full code-level NLQ (n = 1,170; 95.0% flag-Y) and NUJ (n = 945; 93.8% flag-Y) against non-flag-Y OEM-coded LFL and KNS; we distinguish flag-confirmed overall contrasts from code-level mechanism contrasts throughout. Four endpoints were assessed: overall reported serious harm (Death or Injury), thermal injury report share, conditional harm within thermal reports, and conditional harm within blade/tip-fracture reports. Oncology-explicit strata captured narratives naming thoracic, colorectal, gastric, esophageal, hepatopancreatobiliary, or urologic cancer resections while excluding benign bariatric, biliary, appendiceal, hernia, and fibroid procedures. All 2×2 contrasts report maximum-likelihood logistic odds ratios with conventional 95% confidence intervals alongside two-sided Fisher exact P values."
    )

    # [P036] Methods 510(k) (A58-15: remove premature ESM Figure S4A citation)
    set_p_plain(
        paras[36],
        "Across all 605 post-2003 510(k) clearances (decision date ≥ January 1, 2003; administrative censoring December 11, 2026), direct predicates and multi-generation upstream ancestors (depth ≤ 12) were classified as exposed strictly when recalled prior to the descendant clearance date, eliminating future-information leakage (ESM Methods). Because post-2021 GAG clearances incurred zero recalls, GDW and GAG were pooled into one stapler stratum to avoid separation. Manufacturer-clustered Cox models (Efron ties, adjusted for device group and clearance year) evaluated direct predicates, upstream ancestors, linked-only clearances, pooled reprocessed (NLQ+NUJ) versus OEM (LFL+KNS) clearances, and linkage-status recall differences. Competing-risks Fine–Gray subdistribution hazard models (individual-level cmprsk variance plus manufacturer-clustered sensitivity) and Aalen–Johansen cumulative incidence functions (CIFs) contrasted High-Clinical-Risk recalls (mechanical, sterility, powered, or thermal faults) against Administrative/Labeling negative controls [57], supplemented by Andersen–Gill recurrent models and distinct-event time-varying predicate models. All primary tests were two-sided (α = 0.05); an unclustered 1,000-permutation stratified log-rank statistic was retained strictly as an exploratory descriptive sensitivity check."
    )

    # [P038] Methods 300-case (A58-08, A58-15: expand IMDRF on first occurrence!)
    set_p_plain(
        paras[38],
        "Following GRRAS [49–51], a deterministic fixed-seed, equal-allocation stratified sample of 300 MDR narratives was drawn from the 9,552 primary-coded narratives with ≥40 characters (date received 2014–2026) across all eight codes (24 manufacturer-coded Malfunctions plus 13–14 Injury/Death reports per code; n = 192 Malfunctions, n = 108 Injuries/Deaths, unweighted by code volume). Two strictly decoupled programmatic adjudication engines—both blinded to FDA event type—independently assessed clinical harm and failure mechanism: Engine A parsed verbatim Event Description text using negation-guarded surgical harm rules after stripping 21 CFR 803 boilerplate, whereas Engine B evaluated purged FDA International Medical Device Regulators Forum (IMDRF) patient-problem and structured device-problem codes (with a pre-specified fallback operative-escalation rubric solely if patient-problem fields were empty; ESM Methods). Reliability was quantified by Cohen’s κ and paradox-resistant Gwet’s AC1 [50, 51]. Dual-engine consensus identified concordant narrative and coded evidence of clinical harm (potential classification discrepancies) with exact Clopper–Pearson 95% confidence intervals, and 100% of consensus entries underwent verbatim inspection."
    )

    # [P039] Methods Tri-national (A58-09, A58-15: remove premature ESM Table S6/S7 citations!)
    set_p_plain(
        paras[39],
        "Exploratory tri-national recall synchronization across US FDA, UK MHRA, and Health Canada enforced one-to-one greedy minimum-distance pairing within each international agency within ±120 days of US FDA initiation, requiring identical normalized manufacturer (strictly separating OEMs from third-party reprocessors with zero cross-entity matches) and matching surgical device family/sub-product line (ESM Methods). Posting-date differences relative to US FDA public database disclosure (primary transparency endpoint; flagging rows where FDA enforcement report date served as a proxy for an absent public posting date) and firm initiation were evaluated via two-sided Wilcoxon signed-rank tests, supplemented by direct-posting-only and unique-FDA-event-level deduplicated sensitivities. Twenty-six prespecified estimands spanning DiD, logistic contrasts, survival, GRRAS reliability, and tri-national lags were independently cross-verified between Python 3.10 and R 4.5.3 and summarized in a 24-specification multiverse matrix (ESM Methods)."
    )

    # [P042] Results Census para 1 (A58-05, A58-11, A58-15: cite ESM Figure S1A first; remove early S3A!)
    set_p_plain(
        paras[42],
        "Summing per-code openFDA MAUDE censuses across all eight disjoint surgical codes yielded 336,564 all-time report entries (1,702 deaths, 50,561 serious injuries) and 314,665 post-2003 product-code report entries (1,531 deaths, 47,563 injuries; Table 1), including 14 multi-device reports (3 deaths, 3 injuries) co-coded under both GDW and GAG. Of 314,665 post-2003 entries, 291,785 (92.73%; ranging from 86.32% in KNS to 95.13% in NLQ) carried valid post-2003 clinical event dates, while 22,880 (7.27%) lacked an in-window clinical event date (combining missing and pre-2003 event dates in openFDA aggregate counts); in the matched post-ASR quarterly windows, event-date-to-receipt-date coverage was closely balanced across arms (staplers 94.3% pre vs 96.1% post; comparators 93.5% vs 95.9%). Regulatory linkage spanned 992 all-time 510(k) clearances (605 post-2003) and 546 recall records across 159 unique FDA recall events (164 per-code event mentions), including 6 Class I life-threatening events among 114 enforcement-classified events. Mechanical staple, blade, jaw, or clip defects accounted for 310/546 (56.8%) recall records, followed by sterility/packaging breaches (137, 25.1%), powered electronics/software faults (78, 14.3%), thermal/insulation failures (12, 2.2%), and administrative/labeling issues (9, 1.6%; ESM Figure S1A). Six of the eight codes remained VMSR-eligible—all except stapling codes GDW and GAG—while ultrasonic codes LFL and NLQ remained pre-amendment Unclassified (Class U) devices cleared via 510(k) (ESM Table S1)."
    )

    # [P043] Results Census para 2 (A58-10: >8-fold, NOT nearly sixfold! A58-15: cite ESM Table S2 [old S4]!)
    set_p_plain(
        paras[43],
        "Conditional serious harm proportions varied more than eightfold across families, from 4.66% in OEM ultrasonic shears (LFL) to 27.56% in endoscopic approximators (OCW) and 38.70% in internal staplers (GAG; 8.30-fold ratio; Table 1). Surgical staplers dominated fatal and serious morbidity: the deduplicated post-2003 GDW+GAG union totaled 184,597 reports (1,245 deaths, 36,576 injuries; 20.49% harm). Attorney filings (occupation code 003 or legal text) comprised only 1.44% (2,660/184,597) of stapler reports, and excluding them left harm virtually unchanged at 20.23% (1,211 deaths; litigation vs non-litigation OR 2.46, P < 0.0001; ESM Table S2). Stapler filings noting misfiring, malformation, bleeding, or anastomotic leak (n = 108,673) reached 24.89% harm (976 deaths), escalating to 66.80% (546 deaths) whenever open conversion, transfusion, or reoperation occurred (n = 16,844). Oncology-explicit resections amplified conditional harm across every energy and clipping class—most sharply in OEM electrosurgery KNS (21.50% overall to 83.13% [419/504, 19 deaths])—and carried higher conversion, transfusion, or reoperation odds in staplers than benign/bariatric procedures (10.54% vs 9.03%, OR 1.19, 95% CI 1.12–1.26, P < 0.0001) alongside roughly twofold higher mortality fraction (1.21% vs 0.59%; Table 1; ESM Table S2)."
    )

    # [P045] Table 1 title (A58-11: product-code level surgical instruments)
    set_p_plain(
        paras[45],
        "Table 1. Eight-Code Surgical Instrument Surveillance Census, Oncology-Annotated Narrative Subgroup, 510(k) Clearances, and FDA Recalls (2003–2026)"
    )

    # [P049] Results DiD para 1 (A58-04, A58-10: 2017-2019 10,395-12,260 vs 2020-2022 9,752-10,202, 2019 3,079 vs 2022 local high 2,833; A58-15: ESM Table S3 [old S2]!)
    set_p_plain(
        paras[49],
        "Across the 59-quarter clinical-event series (2012Q1–2026Q3), annual stapler filings revealed two distinct reporting regimes (Figure 1; Table 2). While confidential ASR shielded routine stapler malfunctions during 2012–2016, public malfunctions stayed low (2,173–3,829/year) beside 1,003–1,196 annual harm events, inflating apparent harm proportions to 21.7%–34.0% and causing full-series parallel pre-trends to fail (P = 0.0008; ESM Table S3). As ASR unwound and ended in June 2019, public stapler malfunctions tripled to 10,395–12,260/year during 2017–2019 before moderating to 9,752–10,202/year during 2020–2022, while clinical-event serious harm totaled 3,079 in 2019 (75 deaths; 20.07%), 2,189 in 2020 (62 deaths), 2,469 in 2021 (86 deaths), and reached a post-2020 transition-year local high of 2,833 in 2022 (90 deaths; 21.73%, with 10,202 malfunctions and 5 other-type reports among 13,040 total filings). During 2023–2025, annual stapler harm fell 51.7% relative to 2022 by 2024 (1,368 events, 67 deaths; 10.06%) and 49.3% by 2025 (1,436 events, 57 deaths; 11.54%; 2023: 1,833 events, 72 deaths, 12.48%), while malfunctions remained elevated at 11,006–12,853/year. Simultaneously, annual GAG malfunctions jumped 23.1-fold from 39.3/year (2016–2021) to 908.0/year (2024–2025; 930 in 2024, 886 in 2025), reflecting a sharp shift in stapler filing distributions consistent with post-rule cross-code reallocation into GAG (ESM Figure S1B)."
    )

    # [P050] Results DiD para 2 (A58-02, A58-03)
    set_p_plain(
        paras[50],
        "Within the post-ASR full-reporting era (2019Q3–2026Q3), we detected no statistically significant differential pre-trend across any of the three cutpoints (P = 0.176, 0.448, and 0.101; Table 2). Contemporaneously paired 29-quarter calendar Newey–West HAC modeling distinguished the immediate October 8, 2021 publication contrast (2021Q4: −3.23 percentage points relative to concurrent comparators, 95% CI −6.66 to +0.19, P = 0.063) from delayed analytical windows: after the 180-day transition (2022Q3+: −4.90 pp more than comparators, 95% CI −7.31 to −2.49, P = 0.0003) and in the primary post-inventory window (2023Q1+: quarterly harm-report share declined by 6.19 pp more for staplers than for comparators, 95% CI −8.01 to −4.37, P < 0.0001). Specifically, pooled stapler harm-report share fell by 8.45 pp in absolute terms (20.00% to 11.55%) versus a 2.24 pp decline in comparators (5.63% to 3.39%; pooled difference-of-changes −6.21 pp; unweighted paired-quarter DiD −6.19 pp; Figure 1A; Table 2). The post-2023Q1 comparative share shift persisted against ultrasonic-only comparators (−7.11 pp), clip-only comparators (−4.49 pp), and FDA receipt dates (−5.07 pp)."
    )

    # [P051] Results DiD para 3 (A58-02, A58-04, A58-05, A58-15: cite ESM Figure S2!)
    set_p_plain(
        paras[51],
        "Crucially, matched common-window count decomposition (2019Q3–2022Q4 [14 quarters] vs 2023Q1–2026Q3 [15 quarters]; Figure 1B; Table 2, Section C) demonstrated that this share shift reflects structural reporting-mix reallocation rather than confirmed operative harm reduction. Pooled stapler quarterly harm reports declined 39.4% (634.9 to 384.8/quarter) while malfunctions rose 16.0% (2,538.5 to 2,943.8/quarter), yet concurrent comparators (LFL+FZP) simultaneously declined 26.4% in harm reports (67.0 to 49.3/quarter) and rose 25.2% in malfunctions (1,121.6 to 1,404.0/quarter). Although the paired-quarter ratio of geometric quarterly harm-count changes versus pooled comparators was 0.802 (95% CI 0.686–0.938, P = 0.0075; malfunction ratio 0.919, P = 0.060), it proved sensitive to comparator and clock choice—stronger against LFL alone (0.632, P = 0.0029) but null against FZP clips alone (1.083, 95% CI 0.950–1.236, P = 0.221) and under FDA receipt dates (0.893, 95% CI 0.712–1.119, P = 0.311). Late-quarter reporting-delay truncation left the primary clinical-event estimates virtually unchanged (excluding 2026Q3: share −6.26 pp, P < 0.0001, harm ratio 0.786, P = 0.0023; excluding 2026Q2–2026Q3: −6.28 pp, harm ratio 0.778, P = 0.0014; ESM Figure S2). Disaggregating staples (GDW) from reclassified internal staplers (GAG) revealed a pronounced redistribution across stapler product codes consistent with coding migration: GDW harm fell 43.7% (631.3 to 355.3/quarter; malfunctions +8.1%), whereas GAG filings rose 19.3-fold overall—with GAG malfunctions jumping 25.0-fold (8.3 to 207.5/quarter; paired count ratio 15.09, P < 0.0001) and GAG harm rising 8.0-fold (3.7 to 29.5/quarter; ratio 9.31, P < 0.0001; conditional share 30.23% to 12.45%). Without national procedure-volume denominators or model-level recoding linkage, these trajectories document a post-reclassification reporting-mix discontinuity rather than causal operative harm reduction."
    )

    # [P053] Results Energy para 1 (A58-01, A58-06, A58-15: ESM Table S2 [old S4]!)
    set_p_plain(
        paras[53],
        "Purified comparisons isolating flag-Y confirmed reprocessed devices from OEM-coded reports without a positive reprocessing flag revealed opposite overall safety directions across ultrasonic and electrosurgical platforms (Figure 2; Table 2, Section B; ESM Table S2). Among ultrasonic dissecting shears, flag-Y reprocessed NLQ (n = 1,111) exhibited markedly higher overall reported serious harm odds than non-flag-Y OEM-coded LFL (n = 64,543): 12.51% vs 4.58% (OR 2.98, 95% CI 2.49–3.58, P < 0.0001; unpurified code-level OR 2.92). In code-level mechanism queries (NLQ n = 1,170 [95.0% flag-Y] vs non-flag-Y LFL), two prominent signals emerged: thermal injury and burn mentions comprised 19.23% (225/1,170) of NLQ filings versus 4.85% (3,130/64,543) of LFL (OR 4.67, 95% CI 4.02–5.43, P < 0.0001), whereas conditional harm within thermal reports did not differ detectably (26.67% [60/225] vs 25.21% [789/3,130]; OR 1.08, 95% CI 0.79–1.47, P = 0.63); separately, blade or tip-fracture reports carried markedly higher harm odds in NLQ (13.79% [68/493] vs 1.45% [549/37,907] in LFL; OR 10.89, 95% CI 8.32–14.26, P < 0.0001)."
    )

    # [P054] Results Energy para 2 (A58-06: distinguish flag-Y overall vs code-level NUJ mechanism; A58-15: cite ESM Figure S3!)
    set_p_plain(
        paras[54],
        "Endoscopic electrosurgical instruments exhibited the reverse overall contrast owing to severe baseline morbidity in OEM-coded KNS units and accessories (Figure 2; Table 2, Section B; ESM Figure S3). Non-flag-Y OEM-coded KNS (n = 16,263) showed 21.79% overall serious harm—nearly fivefold above OEM-coded LFL—with thermal mentions representing 25.33% (4,119/16,263) of filings and producing serious harm in 44.84% of thermal reports (33 deaths, 1,814 injuries; OR 2.41 vs LFL conditional thermal harm, P < 0.0001). Flag-Y reprocessed NUJ accessories (n = 886) displayed lower overall harm than non-flag-Y KNS (13.88% vs 21.79%; OR 0.58, 95% CI 0.48–0.70, P < 0.0001); in code-level mechanism queries (NUJ n = 945 [93.8% flag-Y]), NUJ also showed lower conditional thermal harm (31.80% [83/261] vs 44.84%; OR 0.57, P < 0.0001), whereas tip-fracture harm showed a non-significant upward point estimate (18.75% [12/64] vs 12.57% [559/4,448]; OR 1.61, P = 0.18). Across all-time clearances, NUJ incurred 54.1 FDA recalls per 100 clearances (20/37) compared with 25.9 for NLQ and 66.1 for KNS (ESM Table S1)."
    )

    # Table 2 patches (A58-02, A58-03, A58-04, A58-06, A58-15)
    t2 = tbls[1]
    trs = t2.findall("w:tr", NS)
    assert len(trs) == 23, f"Expected 23 rows in Table 2, got {len(trs)}"
    # Update specific cells in rows 0..18 (0-indexed)
    # Row 5 (T2R06): Immediate 2021Q4
    set_cell_text(trs[5].findall("w:tc", NS)[5], "Paired-qtr HAC; diff. pre-trend P = 0.176")
    # Row 6 (T2R07): Post-180d
    set_cell_text(trs[6].findall("w:tc", NS)[5], "Paired-qtr HAC; diff. pre-trend P = 0.448")
    # Row 7 (T2R08): 2023Q1+
    set_cell_text(trs[7].findall("w:tc", NS)[0], "Post-ASR Post-Inventory Window (2023Q1–2026Q3): HAC OLS")
    set_cell_text(trs[7].findall("w:tc", NS)[5], "Paired-qtr HAC; diff. pre-trend P = 0.101")
    # Row 8 (T2R09): Binom & Harm Ratio
    set_cell_text(trs[8].findall("w:tc", NS)[0], "Post-ASR Post-Inventory (2023Q1+): Binom & Geom. Harm Ratio")
    set_cell_text(trs[8].findall("w:tc", NS)[3], "OR 0.888; Ratio 0.802 (0.686–0.938)")
    set_cell_text(trs[8].findall("w:tc", NS)[5], "Pooled-comparator ratio; null vs FZP/receipt")
    # Row 11-15 (Section B): clarify OEM-coded non-flag-Y & code-level mechanisms
    set_cell_text(trs[11].findall("w:tc", NS)[0], "Ultrasonic NLQ (flag Y) vs Non-Flag-Y OEM LFL: Overall Harm")
    set_cell_text(trs[12].findall("w:tc", NS)[0], "Ultrasonic NLQ (all) vs Non-Flag-Y OEM LFL: Thermal Share")
    set_cell_text(trs[13].findall("w:tc", NS)[0], "Ultrasonic NLQ (all) vs Non-Flag-Y OEM LFL: Blade-Fracture Harm")
    set_cell_text(trs[14].findall("w:tc", NS)[0], "Electrosurgical NUJ (flag Y) vs Non-Flag-Y OEM KNS: Overall Harm")
    set_cell_text(trs[15].findall("w:tc", NS)[0], "Conditional Thermal Harm: Non-Flag-Y KNS vs Non-Flag-Y LFL")

    # Section C (rows 16..22 -> T2R17..T2R23): fix Row 19 (T2R20) column mismatch by replacing it with 3 properly-columned rows!
    set_cell_text(trs[16].findall("w:tc", NS)[0], "C. Matched Common-Window Stapler Count & Cross-Code Shift Decomposition (2023Q1–2026Q3 vs 2019Q3–2022Q4)")
    set_cell_text(trs[17].findall("w:tc", NS)[3], "Share DiD / Paired Geom. Ratio (95% CI)")
    set_cell_text(trs[18].findall("w:tc", NS)[0], "Pooled Staplers (GDW+GAG vs LFL+FZP)")
    set_cell_text(trs[18].findall("w:tc", NS)[3], "Share −6.19 pp (−8.01 to −4.37); Ratio 0.802 (0.686–0.938)")
    set_cell_text(trs[18].findall("w:tc", NS)[5], "Comparators also fell −26.4%; non-causal")

    # Replace trs[19] (old T2R20) with 3 clean properly-columned rows cloned from trs[18]
    sens_rows_data = [
        (
            "Sensitivity: Staplers vs FZP Clips Only",
            "FZP: 18.0/q harm; 447.1/q malf (3.87%)",
            "FZP: 32.6/q harm; 397.1/q malf (7.59%)",
            "Share −4.49 pp (−5.71 to −3.27); Ratio 1.083 (0.950–1.236)",
            "<0.0001 / 0.221",
            "Harm-count ratio null vs clip-only comparator",
        ),
        (
            "Sensitivity: Staplers vs LFL Ultrasonic Only",
            "LFL: 31.3/q harm; 956.9/q malf (3.17%)",
            "LFL: 34.4/q harm; 724.5/q malf (4.53%)",
            "Share −7.11 pp (−9.37 to −4.86); Ratio 0.632 (0.474–0.842)",
            "<0.0001 / 0.0029",
            "Stronger contrast vs ultrasonic-only comparator",
        ),
        (
            "Sensitivity: FDA Receipt-Date Clock (vs LFL+FZP)",
            "Stap: 430.5/q harm; 3,034.3/q malf (12.42%)",
            "Stap: 698.1/q harm; 2,665.8/q malf (20.75%)",
            "Share −5.07 pp (−7.53 to −2.61); Ratio 0.893 (0.712–1.119)",
            "0.0002 / 0.311",
            "Harm-count ratio null on FDA receipt dates",
        ),
    ]
    # Also update GDW Only, GAG Only, Concurrent Comparators (old trs[20..22])
    set_cell_text(trs[20].findall("w:tc", NS)[3], "Share −6.25 pp (−8.11 to −4.40); Ratio 0.738 (0.637–0.855)")
    set_cell_text(trs[20].findall("w:tc", NS)[5], "Consistent with cross-code shift into GAG")
    set_cell_text(trs[21].findall("w:tc", NS)[3], "Harm Ratio 9.31 (3.95–21.94); Malf Ratio 15.09 (4.98–45.74)")
    set_cell_text(trs[21].findall("w:tc", NS)[5], "25.0-fold malfunction surge; coding reallocation")
    set_cell_text(trs[22].findall("w:tc", NS)[0], "Concurrent Comparators (LFL+FZP)")
    set_cell_text(trs[22].findall("w:tc", NS)[5], "Concurrent secular shift precludes causal claim")

    # Insert 3 new rows at position of trs[19], then remove old trs[19]
    idx_old_19 = list(t2).index(trs[19])
    for offset, row_vals in enumerate(sens_rows_data):
        new_tr = copy.deepcopy(trs[18])
        for tc, val in zip(new_tr.findall("w:tc", NS), row_vals):
            set_cell_text(tc, val)
        t2.insert(idx_old_19 + offset, new_tr)
    t2.remove(trs[19])

    # [P057] Table 2 Footnote (A58-02, A58-15: update ESM Table S3 [old S2]!)
    set_p_plain(
        paras[57],
        "ASR = Alternative Summary Reporting; CI = confidence interval; DiD = difference-in-differences; DOE = date of clinical event; HAC = Newey–West heteroskedasticity- and autocorrelation-consistent (lag 4); OR = odds ratio; pp = percentage points. Post-ASR DiD inference uses contemporaneously paired 29-quarter calendar HAC (df = 27); legacy stacked 58-row panel HAC sensitivities are detailed in ESM Table S3. All additive HAC OLS estimates (−6.71 pp, −3.23 pp, −4.90 pp, −6.19 pp, and sensitivity share shifts) reflect unweighted quarterly-mean differences, whereas displayed pre/post percentages reflect pooled event-weighted proportions; paired geometric count-change ratios equal exp(β) from paired-quarter log-count HAC OLS (ESM Methods). Oncology-explicit DiD spans pre-ASR and post-ASR eras and is descriptive only. Overall reprocessed contrasts restrict to flag-Y records (NLQ n = 1,111; NUJ n = 886); mechanism sub-queries compare code-level NLQ (n = 1,170; 95.0% Y) and NUJ (n = 945; 93.8% Y) against non-flag-Y OEM-coded comparators. All 26 prespecified estimands achieved exact Python 3.10 and R 4.5.3 parity (max |Δ| = 6.63 × 10−8)."
    )

    # [P060] Results 510(k) Survival (A58-07, A58-15: ESM Table S4 [old S9], ESM Figure S4!)
    set_p_plain(
        paras[60],
        "Among 605 post-2003 510(k) clearances (552 [91.2%] linked to FDA Summary predicates), 108 experienced a first recall—100 High-Clinical-Risk and 8 Administrative/Labeling events (ESM Table S4; ESM Figure S4). Strictly time-anchored models showed no elevated hazard from single-step direct prior-recalled predicates (150 exposed; manufacturer-clustered Cox aHR 1.11, 95% CI 0.69–1.77, P = 0.67; Fine–Gray High-Risk sHR 1.17, P = 0.54). Extending traversal to multi-generation upstream prior-recalled ancestors (376 exposed) yielded a consistent ~60% directional point elevation that did not reach statistical significance under unified two-sided regression testing: 10-year Aalen–Johansen CIF was 19.3% vs 14.0%, with individual-level Fine–Gray sHR 1.63 (95% CI 0.96–2.77, P = 0.072; Gray’s test P = 0.148; manufacturer-clustered Fine–Gray sensitivity P = 0.214), manufacturer-clustered Cox aHR 1.60 (95% CI 0.80–3.20, P = 0.19), linked-only Cox aHR 1.84 (P = 0.12), and Andersen–Gill recurrent aHR 1.39 (P = 0.21; exploratory unclustered two-sided 1,000-permutation log-rank P = 0.029). Administrative negative controls (sHR 1.21, P = 0.79), time-varying direct-predicate models (High-Risk aHR 0.85, P = 0.49; Admin aHR 0.71, P = 0.50), and linkage-status recall comparisons (aHR 0.75, 95% CI 0.39–1.44, P = 0.38) showed no statistically significant differences. Clearance-level recall hazards did not differ detectably between the pooled reprocessed (NLQ+NUJ, 11/61 recalled [18.0%]) and OEM energy groups (LFL+KNS, 30/179 recalled [16.8%]; aHR 0.88, 95% CI 0.37–2.07, P = 0.76; unadjusted recall proportions were 15.4% [4/26] for NLQ vs 13.8% [13/94] for LFL and 20.0% [7/35] for NUJ vs 20.0% [17/85] for KNS), leaving the relationship between MAUDE ultrasonic reporting signals and formal recall activity uncertain."
    )

    # [P062] Results 300-Case Audit (A58-08, A58-15: ESM Table S4 [old S9], ESM Table S5 [old S3]!)
    set_p_plain(
        paras[62],
        "Across the 300-case equal-allocation stratified narrative sample (date received 2014–2026; Engine B pre-IMDRF fallback triggered in 0/300 cases because all sampled entries contained populated FDA patient-problem fields), the two blinded programmatic engines achieved moderate reliability by Cohen’s κ and moderate-to-substantial agreement by Gwet’s AC1 (Figure 3A; ESM Table S4): clinical harm κ = 0.484 (95% CI 0.372–0.596; raw agreement 78.7%; AC1 = 0.646) and failure mechanism κ = 0.466 (AC1 = 0.540). Under conservative dual-engine consensus, 8 of 192 sampled manufacturer-coded Malfunction reports (equal-allocation audit yield 4.2%, exact Clopper–Pearson 95% CI 1.8%–8.0%) contained concordant narrative and IMDRF evidence of clinical harm (potential classification discrepancies): 3/24 (12.5%) in OCW, 2/24 (8.3%) in GAG, 1/24 (4.2%) each in GDW, NLQ, and NUJ, and 0/24 in LFL, KNS, and FZP. Verbatim inspection of all 8 consensus narratives confirmed documented patient harm in every entry (ESM Table S5). Excluding two OCW literature-review MDRs (15320428 and 12497764) yielded 6/190 (3.2%, exact 95% CI 1.2%–6.7%) among single-case surgical malfunction reports (6/192 [3.1%] of the original sample), including a 2026 reprocessed ultrasonic shear filing (NLQ, MDR 24221014) during laparoscopic ovarian cystectomy coded as a Malfunction despite a <0.5 cm small-bowel defect with oozing requiring four-suture serosal repair, alongside colectomy staple-line hemorrhage (GAG, MDR 17756917), bowel division requiring hand oversewing for insufficient staple rows (GAG, MDR 17715237), incomplete B-shape staple formation causing leakage and bleeding (GDW, MDR 3554790), and reprocessed vessel-sealer tissue tearing (NUJ, MDR 11900876)."
    )

    # [P063] Results Tri-National (A58-09, A58-15: ESM Table S6 [old S5], S7 [old S6], S8 [old S7]!)
    set_p_plain(
        paras[63],
        "In the tri-national synchronization audit, the interval from firm recall initiation to US FDA public database posting was a median of +51.0 days across 159 unique FDA events (IQR 35.5–78.0; range 14–1,275 days). Exploratory OEM-family, sub-product-concordant one-to-one matching within each agency (±120 days) yielded 18 posting-date pairs—8 Health Canada and 10 UK MHRA notices across 16 unique FDA recall events (FDA events 90362 and 96750 matched once per agency; 6/18 pairs using FDA enforcement report-date proxies; including 1 exact reprocessor-to-reprocessor Stryker Harmonic Focus pair and 0 cross-manufacturer leaks; ESM Table S6). Every matched international notice (18/18 pairs; all 16/16 unique FDA events) was publicly posted before US FDA disclosure (Figure 3B; ESM Table S4), with a pooled pair-level median lead of −33.0 days (IQR −47.8 to −25.2, Wilcoxon P = 0.0002) and identical −33.0-day medians for Health Canada (8/8 earlier, P = 0.01) and UK MHRA (10/10 earlier, P = 0.006). Results remained invariant in event-level deduplicated inference across the 16 unique FDA events (16/16 earlier; event-mean median −33.0 days, IQR −47.2 to −25.8, P = 0.0004; earliest-notice median −33.0 days, P = 0.0004) and when restricting strictly to the 12 pairs with direct FDA public posting dates (12/12 earlier; median −34.0 days, IQR −50.8 to −17.0, P = 0.0005). Relative to firm initiation, matched international portals published at a median of +15.0 days (IQR +10.0 to +19.8; range −63 to +70; 3/18 before FDA initiation; P = 0.007). Python 3.10 and R 4.5.3 achieved 26/26 exact parity across prespecified estimands (max |Δ| = 6.63 × 10−8; ESM Table S7), and all 24 sensitivity specifications are mapped in ESM Table S8 and ESM Figure S2."
    )

    # [P065] Discussion para 1 (A58-02, A58-03, A58-04, A58-11; Ref [56] = Bernal)
    set_p_plain(
        paras[65],
        "This 24-year multi-agency device-vigilance audit across 314,665 post-2003 product-code MAUDE report entries, 992 510(k) clearances, 546 FDA recalls, and matched Health Canada and UK MHRA notices separates passive reporting discontinuities from actionable clinical safety signals. Our matched common-window stapler decomposition addresses a central methodological challenge in post-market regulatory evaluation [5, 7, 10, 56, 58]. Ending confidential ASR in June 2019 tripled public stapler malfunction disclosures, and in the post-inventory window after 2023Q1, stapler conditional harm-report share declined by 6.19 percentage points more than concurrent comparators (vs −3.23 pp at October 2021 rule publication, P = 0.063). Yet decomposing quarterly counts across identical post-ASR windows shows why passive share declines cannot prove lower operative harm: reclassified GAG malfunctions rose 25.0-fold and GAG harm rose 8.0-fold (consistent with cross-code reallocation from GDW), concurrent comparators declined 26.4% in harm reports and rose 25.2% in malfunctions, and the paired geometric harm-count ratio (0.802 vs pooled comparators) attenuated to null against clip-only comparators (1.083, P = 0.221) and FDA receipt dates (0.893, P = 0.311). Aligned with READUS-PV [48], passive surveillance without utilization denominators documents reporting transparency and reallocation—not verified operative safety gains."
    )

    # [P066] Discussion para 2 (A58-01, A58-06, A58-16)
    set_p_plain(
        paras[66],
        "By contrast, the divergent post-market patterns between reprocessed ultrasonic shears (NLQ) and reprocessed electrosurgery (NUJ) provide concrete guidance for hospital value-analysis and sustainability programs [28–34]. While environmental and economic evaluations highlight legitimate waste and cost savings from instrument reprocessing [30–34], post-market safety signals cannot be generalized across energy modalities. Prior experimental and clinical studies have documented thermal spread, retained organic debris, and component wear across single-use and reprocessed energy devices [20–23, 28, 29]; as a mechanistic hypothesis warranting direct engineering testing, cyclic high-frequency (~55.5 kHz) mechanical stress, chemical cleaning, and resterilization of ultrasonic titanium waveguides may predispose reprocessed shears to blade micro-fracture propagation, tissue-pad degradation, and latent thermal transfer. Whereas non-flag-Y OEM-coded ultrasonic blade fractures (LFL) rarely resulted in reported patient injury (1.45%), code-level reprocessed NLQ blade fractures showed markedly higher harm odds (13.79%; OR 10.89) alongside elevated thermal-report share (19.23% vs 4.85%; OR 4.67, with similar conditional harm within thermal reports at 26.67% vs 25.21%)—illustrated verbatim by NLQ MDR 24221014 (where the two programmatic engines differed on failure mechanism), in which a <0.5 cm small-bowel defect requiring four-suture repair was filed as a Malfunction. Conversely, OEM-coded endoscopic electrosurgery (KNS) encompasses full electrosurgical units and high-energy monopolar/bipolar accessories carrying 21.79% overall serious harm (83.13% among oncology-explicit KNS filings) and 44.84% conditional harm within thermal reports [20, 21, 23, 27], whereas reprocessed NUJ covers selected handpiece accessories whose overall harm (13.88%) remained below KNS despite a non-significant upward tip-fracture trend (18.75% vs 12.57%). Hospital value-analysis committees may therefore consider targeted, device-specific institutional safety audits of reprocessed ultrasonic shears (acknowledging absent procedural denominators) during high-risk dissections adjacent to bowel, nerves, or major vessels, while maintaining active-electrode and insulation monitoring across all electrosurgical systems."
    )

    # [P067] Discussion para 3 (A58-07, A58-08, A58-09; Refs [54, 55] = Beddoe-Rosendo & Aimer/Baldridge)
    set_p_plain(
        paras[67],
        "Our supplementary 510(k) survival, narrative screening, and tri-national synchronization analyses highlight three complementary regulatory surveillance gaps [39–45, 52–55]. First, unlike less concentrated cardiovascular or infusion-pump markets, duopolistic OEM concentration in surgical instruments widens manufacturer-clustered variance: direct predicates were null (aHR 1.11, P = 0.67), and the ~60% directional elevation for multi-generation upstream ancestors remained non-significant in two-sided regression (clustered Cox aHR 1.60, P = 0.19; individual-level Fine–Gray sHR 1.63, P = 0.072; clustered sensitivity P = 0.214; Gray’s test P = 0.148). Clearance-level recall hazards did not differ detectably between pooled reprocessed and OEM energy clearances (aHR 0.88, 95% CI 0.37–2.07, P = 0.76), leaving the link between MAUDE ultrasonic signals and formal recalls uncertain. Second, identifying concordant narrative and IMDRF evidence of bleeding, tissue tearing, anastomotic oversewing, and bowel perforation in 4.2% of sampled coded Malfunctions (6/190 [3.2%] single-case reports) [4, 5, 7] supports automated FDA intake rules flagging Malfunctions bearing active IMDRF patient-problem codes for classification review. Third, all 16 matched FDA recall events (18/18 agency pairs) had an earlier Health Canada or UK MHRA public notice by a median of 33 days (34 days in direct-posting pairs) [54, 55], supporting automated multi-agency public safety feeds alongside routine manufacturer notifications."
    )

    # [P068] Discussion Limitations (concise, crystal clear; ESM Table S9 [old S8]!)
    set_p_plain(
        paras[68],
        "Key limitations require transparent acknowledgment (ESM Table S9). First, MAUDE lacks national utilization denominators, so percentages represent conditional report shares rather than surgical incidence, and count ratios cannot adjust directly for COVID-19 volume shifts or 2024 VMSR updates; 7.27% of post-2003 entries lacked in-window clinical event dates (combining missing and pre-2003 dates in aggregate openFDA queries), though coverage was balanced across arms and late-quarter truncation left estimates unchanged. Second, HTTP 401 restrictions barred pre-June-2019 ASR zip downloads; anchoring DiD in 2019Q3–2026Q3 avoided confidential ASR reporting with no differential pre-trends detected, but nonsignificant pre-trend tests cannot prove equivalence, delayed baselines include post-publication quarters, and aggregate code series cannot track individual recoded filings or isolate engineering mechanisms, case mix, or device generation. Third, non-flag-Y OEM coding does not independently confirm original manufacture, mechanism queries ran at code level (95.0% NLQ and 93.8% NUJ flag-Y), oncology-explicit strata capture only explicitly annotated narratives (with ASR-confounded descriptive pre/post OR 1.28 and small NLQ n = 14). Fourth, the 300-case equal-allocation audit (24 malfunctions/code) gives unweighted yields rather than volume-weighted prevalence and used programmatic engines rather than blinded surgeon chart review (false negatives unexamined). Fifth, multi-generation 510(k) regression remained non-significant, and tri-national pairing (18 pairs across 16 FDA events; 6 proxies) compares public posting dates rather than hospital receipt of private recall letters."
    )

    # [P070] Conclusion (A58-01, A58-04, A58-07, A58-08, A58-09)
    set_p_plain(
        paras[70],
        "FDA’s 2019 ASR termination and 2021 Class I-to-II surgical stapler reclassification transformed public malfunction visibility and accompanied a 25.0-fold surge in GAG filings consistent with cross-code reallocation, but matched common-window decomposition shows that passive MAUDE shifts cannot prove causal reductions in operative injury. Conversely, reprocessed ultrasonic shears show higher overall harm odds, higher thermal-report share (with comparable conditional thermal harm), and markedly elevated blade-fracture harm odds relative to OEM-coded shears, while 4.2% of sampled coded malfunctions (3.2% single-case) contain concordant evidence of clinical harm and all 16 matched FDA recall events were posted publicly earlier by Health Canada or UK MHRA (median 33 days). Implementing targeted institutional safety audits and risk-stratified oversight of reprocessed ultrasonic shears (acknowledging absent procedural denominators), automating FDA IMDRF malfunction-to-harm intake cross-checks, and integrating international regulatory safety feeds into hospital materials-management systems offer immediate, evidence-based safeguards for surgical device vigilance."
    )

    # [P077] Availability of Data and Material (A58-16: direct choiben314/510k-lineage URL)
    set_p_plain(
        paras[77],
        "Availability of Data and Material: All primary regulatory datasets are publicly downloadable via the US FDA openFDA Device APIs (https://open.fda.gov/apis/device/), the Federal Register API (https://www.federalregister.gov/developers/documentation/api/v1), UK GOV.UK APIs (https://www.gov.uk), the Health Canada Recalls Portal (https://recalls-rappels.canada.ca), and the open CC-BY-4.0 FDA 510(k) predicate archive (https://github.com/choiben314/510k-lineage). SHA-256 checksum manifests and summary tables will be archived on Zenodo upon publication and shared upon reasonable academic request."
    )

    # Reorder References 54, 55, 56 (P137, P138, P139) so [1..58] is 100% strictly sequential!
    # Old P137=54 (Bernal), P138=55 (Beddoe-Rosendo), P139=56 (Aimer)
    # New P137=54 (Beddoe-Rosendo), P138=55 (Aimer), P139=56 (Bernal)
    ref54_old = p_text(paras[137])[4:]  # strip "54. "
    ref55_old = p_text(paras[138])[4:]  # strip "55. "
    ref56_old = p_text(paras[139])[4:]  # strip "56. "
    set_p_plain(paras[137], "54. " + ref55_old)
    set_p_plain(paras[138], "55. " + ref56_old)
    set_p_plain(paras[139], "56. " + ref54_old)

    # [P144-P146] Figure Legends (A58-02, A58-04, A58-08, A58-09, A58-12, A58-14)
    set_p_plain(
        paras[144],
        "Figure 1. Post-Market Reporting Discontinuity and Matched Common-Window Count Decomposition Around FDA 2019 ASR Termination and 2021 Class I-to-II Surgical Stapler Reclassification (86 FR 56195). (A) Quarterly conditional harm-report share (% of submitted MAUDE reports by clinical event date, 2012Q1–2026Q3) for pooled surgical staplers (GDW+GAG, red) versus concurrent surgical comparators (LFL+FZP, blue), marking the active confidential ASR era, June 2019 ASR termination, October 2021 Final Rule publication, 2022Q3 post-180-day transition, and 2023Q1+ post-inventory window (paired-quarter comparative share shift −6.19 pp relative to comparators, 95% CI −8.01 to −4.37, P < 0.0001; paired geometric harm-count change ratio 0.802, 95% CI 0.686–0.938, P = 0.0075; null against clip-only comparators [P = 0.221] and on FDA receipt dates [P = 0.311]; passive surveillance without procedural denominators, non-causal). (B) Matched common-window fold-change decomposition comparing 2023Q1–2026Q3 (15 quarters) versus 2019Q3–2022Q4 (14 quarters): GDW harm −43.7% (631 to 355/quarter) and malfunctions +8.1%, concurrent comparator harm −26.4% (67 to 49/quarter) and malfunctions +25.2%, contrasted with 25.0-fold GAG malfunction surge (8.3 to 207.5/quarter) and 8.0-fold GAG harm surge (3.7 to 29.5/quarter) consistent with cross-code reallocation. ASR = Alternative Summary Reporting; CI = confidence interval; DiD = difference-in-differences; FDA = US Food and Drug Administration; FZP = implantable vascular/ligating clips; GAG = internal surgical staplers; GDW = implantable staples/staplers; LFL = OEM-coded ultrasonic shears; MAUDE = Manufacturer and User Facility Device Experience; pp = percentage points."
    )
    set_p_plain(
        paras[145],
        "Figure 2. Divergent Safety Profile of Reprocessed Versus Original-Equipment Energy Instruments and Selected Stapler Subgroup Contrasts. (A) Mechanism-stratified MAUDE proportions comparing non-flag-Y OEM-coded ultrasonic shears (LFL), reprocessed ultrasonic shears (NLQ; flag-Y confirmed n = 1,111 for overall reported harm and code-level n = 1,170 [95.0% flag-Y] for mechanism sub-queries), non-flag-Y OEM-coded endoscopic electrosurgery (KNS), and reprocessed electrosurgery (NUJ; flag-Y confirmed n = 886 overall and code-level n = 945 [93.8% flag-Y] for mechanisms). (B) Maximum-likelihood logistic odds ratios with conventional 95% CIs (log scale) and two-sided Fisher exact P values for energy-device contrasts (upper group) and stapler subgroup contrasts (lower group, including litigation audit and oncology versus benign conversion, transfusion, or reoperation composite). CI = confidence interval; KNS = OEM-coded endoscopic electrosurgery; LFL = OEM-coded ultrasonic shears; MAUDE = Manufacturer and User Facility Device Experience; NLQ = reprocessed ultrasonic shears; NUJ = reprocessed endoscopic electrosurgery; OEM = original-equipment manufacturer; OR = odds ratio."
    )
    set_p_plain(
        paras[146],
        "Figure 3. Programmatic Narrative Audit and Tri-National Recall Disclosure Synchronization. (A) Equal-allocation, code-stratified concordant clinical harm inside sampled manufacturer-coded Malfunctions (n = 192 across eight codes; pooled yield 8/192 [4.2%], exact 95% CI 1.8%–8.0%; 6/190 [3.2%] single-case excluding two literature-review reports; inter-engine Harm κ = 0.484, Gwet’s AC1 = 0.646; Mechanism κ = 0.466, AC1 = 0.540). (B) Cleveland dot-interval plot of all 18 agency-matched one-to-one OEM-concordant tri-national recall pairs (8 Health Canada, 10 UK MHRA) across 16 unique FDA recall events (hollow circles and † denote 6 pairs using FDA enforcement report-date proxies; repeated FDA events #90362 and #96750 and distinct 2020 Medtronic events #86214 and #86886 are explicitly identified), showing 100.0% earlier international public disclosure relative to US FDA posting (pooled and event-level medians −33.0 days, P ≤ 0.0004; direct-posting-only n = 12 median −34.0 days, P = 0.0005; US FDA initiation-to-posting lag +51.0 days across 159 events). AC1 = Gwet’s agreement coefficient; CI = confidence interval; FDA = US Food and Drug Administration; FZP = vascular/ligating clips; GAG = internal surgical staplers; GDW = implantable staples/staplers; KNS = OEM-coded endoscopic electrosurgery; LFL = OEM-coded ultrasonic shears; MHRA = Medicines and Healthcare products Regulatory Agency; NLQ = reprocessed ultrasonic shears; NUJ = reprocessed electrosurgery; OCW = endoscopic tissue approximators; OEM = original-equipment manufacturer."
    )

    # Compute exact updated word counts for IMRAD main text (paras 22..70, excluding blank spacers and table titles/footnotes)
    # Use identical convention to v3.3: count words in paras 22..70 excluding Table 1/2 title & footnote paras (44,45,46,47,55,56,57,58)
    main_paras = [p_text(paras[i]) for i in range(22, 71) if i not in (44, 45, 46, 47, 55, 56, 57, 58)]
    main_words = sum(len(s.split()) for s in main_paras)
    COUNTS["abstract"] = abs_words
    COUNTS["key_points"] = kp_words
    COUNTS["main_text"] = main_words

    # [P008] Manuscript Counts — exact!
    set_p_plain(
        paras[8],
        f"Manuscript Counts: Abstract: {abs_words} words; Key Points: {kp_words} words (3 bullets); Main Text: {main_words:,} words; Tables: 2 main, 9 supplementary; Figures: 3 main, 4 supplementary; References: 58."
    )


# ==============================================================================
# 2. PATCH SUPPLEMENTARY_MATERIAL.DOCX
# ==============================================================================
def transform_supplementary(root: ET.Element):
    body, paras, tbls = get_body_paras_and_tables(root)
    assert len(tbls) == 9, f"Expected 9 tables in ESM, got {len(tbls)}"

    # [P002] Title (A58-11)
    set_p_plain(paras[2], NEW_TITLE)

    # [P009] ESM Methods 1 (A58-05, A58-16)
    set_p_lead_bold(
        paras[9],
        "1. Data Acquisition and Cryptographic Integrity: ",
        "All eight target FDA surgical product codes (GDW, GAG, LFL, NLQ, NUJ, KNS, FZP, OCW) were audited programmatically against excluded general monopolar electrosurgery codes (GEI, NAY, OLO) and unrelated regulatory suites to confirm zero overlap. Primary records were retrieved on December 14, 2026 (75 days after 2026Q3) from official public openFDA Device APIs (classification, 510(k), recall, enforcement, and adverse-event endpoints), the Federal Register API (Documents 2019-08260, 2021-22041, 2021-22042, and 2024-19414), the open CC-BY-4.0 FDA 510(k) Summary PDF citation dataset (https://github.com/choiben314/510k-lineage; 141,040 verified edges with 100% [633/633] external upstream ancestor resolution), GOV.UK Search and Content APIs for UK MHRA Field Safety Notices (45 strict surgical entries), and Health Canada Category 144 medical-device recalls (36 strict surgical entries). All 11 raw public archive files (9.88 MB) were cryptographically sealed with SHA-256 digests prior to analysis. Study reporting followed STROBE, RECORD, and GRRAS guidelines while incorporating spontaneous safety database transparency principles aligned with READUS-PV."
    )

    # [P010] ESM Methods 2 (A58-02, A58-03, A58-05)
    set_p_lead_bold(
        paras[10],
        "2. Dual-Clock DiD, Paired Geometric Count-Change Ratios, and Event-Date Eligibility: ",
        "Quarterly balanced panels (2012Q1–2026Q3, 59 quarters per arm, excluding partial 2026Q4) were constructed separately by clinical event occurrence date (primary clinical clock; 291,785/314,665 [92.73%] post-2003 entries with valid post-2003 event dates, ranging from 86.32% in KNS to 95.13% in NLQ; matched-window event-to-receipt ratios 94.3%–96.1% for staplers and 93.5%–95.9% for comparators) and FDA receipt date (reporting-clock audit) via exact daily openFDA count aggregation. To eliminate cross-arm lag adjacency in stacked time series, primary post-Alternative Summary Reporting (ASR) full-reporting era inference (2019Q3–2026Q3, 29 quarters) fitted contemporaneously paired calendar-quarter difference series (Y_stapler,q − Y_comparator,q) with Newey–West heteroskedasticity- and autocorrelation-consistent (HAC) lag-4 standard errors and finite-sample t-distributions (df = 27) across three prespecified cutpoints: October 8, 2021 Final Rule publication (86 FR 56195; 2021Q4), first full quarter post-180-day compliance transition ending April 6, 2022 (2022Q3), and a prespecified delayed analytical post-inventory window (2023Q1–2026Q3; noting delayed baselines include post-publication quarters). For matched common-window count decomposition (2019Q3–2022Q4 [14 quarters] vs 2023Q1–2026Q3 [15 quarters]), paired-quarter geometric harm- and malfunction-count change ratios were computed as exp(β_1) from lag-4 HAC OLS fitted to quarterly log-count differences ln(count_stapler,q + 0.5) − ln(count_comparator,q + 0.5) on a post-2023Q1 indicator (representing the post-vs-pre ratio of geometric mean quarterly counts in staplers divided by the corresponding ratio in comparators). Late-quarter reporting-delay truncation excluding 2026Q3 (28 quarters: share −6.26 pp, P < 0.0001; harm ratio 0.786, P = 0.0023) and excluding 2026Q2–2026Q3 (27 quarters: −6.28 pp; harm ratio 0.778, P = 0.0014) confirmed robustness against late filing lag. Legacy stacked 58-row panel HAC sensitivities and event-weighted binomial-logit DiD models were cross-verified identically between Python 3.10 and R 4.5.3."
    )

    # [P012] ESM Methods 4 (A58-08, A58-09, A58-15: expand IMDRF!)
    set_p_lead_bold(
        paras[12],
        "4. Strictly Decoupled 300-Case Narrative Audit and Exploratory Agency-Matched Tri-National Pairing: ",
        "A deterministic fixed-seed, equal-allocation stratified sample (n = 300 from 9,552 primary-coded narratives with ≥40 characters, date received 2014–2026: 24 Malfunctions + 13–14 Injury/Death reports per code; 192 Malfunctions and 108 Injuries/Deaths, unweighted by code volume) was evaluated by two strictly decoupled programmatic engines both blinded to FDA event classification: Engine A analyzed exclusively verbatim Event Description text (stripping 21 CFR 803 boilerplate and applying negation-guarded surgical harm rules), whereas Engine B analyzed purged FDA International Medical Device Regulators Forum (IMDRF) patient-problem codes (removing non-harm/uninformative terms such as 'No ...', 'Insufficient Information', 'No Code Available', 'Not Applicable', 'Unknown', 'Appropriate ...', and 'Other (...)') and structured device-problem codes (pre-specified operative-escalation fallback triggered in 0/300 cases because all sampled entries had populated patient-problem fields). Exploratory tri-national recall matching enforced exact normalized manufacturer identity (strictly separating OEMs from third-party reprocessors), sub-product-line concordance, symmetric ±120-day matching around US FDA initiation date, and greedy minimum-distance one-to-one pairing within each international agency (flagging 6/18 pairs where FDA enforcement report date served as a proxy for an absent public posting date, supplemented by direct-posting-only [n = 12] and unique-FDA-event-level [n = 16] sensitivities)."
    )

    # --- Patch content inside the 9 Supplementary Tables BEFORE reordering them ---
    # Old indices inside `body`:
    # Old S1: children 14, 15 (tbl 0), 16
    # Old S2: children 17, 18 (tbl 1), 19  -> becomes NEW S3
    # Old S3: children 20, 21 (tbl 2), 22  -> becomes NEW S5
    # Old S4: children 23, 24 (tbl 3), 25  -> becomes NEW S2
    # Old S5: children 26, 27 (tbl 4), 28  -> becomes NEW S6
    # Old S6: children 29, 30 (tbl 5), 31  -> becomes NEW S7
    # Old S7: children 32, 33 (tbl 6), 34  -> becomes NEW S8
    # Old S8: children 35, 36 (tbl 7), 37  -> becomes NEW S9
    # Old S9: children 38, 39 (tbl 8), 40  -> becomes NEW S4

    ch = list(body)
    blocks = {
        "old_S1": (ch[14], ch[15], ch[16]),
        "old_S2": (ch[17], ch[18], ch[19]),
        "old_S3": (ch[20], ch[21], ch[22]),
        "old_S4": (ch[23], ch[24], ch[25]),
        "old_S5": (ch[26], ch[27], ch[28]),
        "old_S6": (ch[29], ch[30], ch[31]),
        "old_S7": (ch[32], ch[33], ch[34]),
        "old_S8": (ch[35], ch[36], ch[37]),
        "old_S9": (ch[38], ch[39], ch[40]),
    }

    # Patch Old S4 -> New S2 (16-stratum contingency matrix)
    t_title, t_el, t_fn = blocks["old_S4"]
    set_p_plain(t_title, "Supplementary Table S2. Complete Sixteen-Stratum Contingency Matrix (OEM-Coded vs Reprocessed Energy, Oncology, and Litigation Audit)")
    for tr in t_el.findall("w:tr", NS)[1:]:
        c0 = tr.findall("w:tc", NS)[0]
        txt0 = p_text(c0)
        if "NLQ vs Non-Flag-Y" in txt0:
            set_cell_text(c0, txt0.replace("NLQ vs Non-Flag-Y", "NLQ (All) vs Non-Flag-Y"))
        elif "NUJ vs Non-Flag-Y" in txt0:
            set_cell_text(c0, txt0.replace("NUJ vs Non-Flag-Y", "NUJ (All) vs Non-Flag-Y"))
    set_p_plain(t_fn, "Overall purified reprocessed rows restrict to flag-confirmed Y (NLQ n = 1,111; NUJ n = 886); thermal and fracture rows compare code-level NLQ (n = 1,170; 95.0% Y) and NUJ (n = 945; 93.8% Y) against non-flag-Y OEM-coded comparators. Odds ratios and 95% CIs are maximum-likelihood logistic estimates paired with two-sided Fisher exact P values; all 16 contrasts cross-verified identically between Python 3.10 and R 4.5.3.")

    # Patch Old S2 -> New S3 (11-spec DiD matrix)
    t_title, t_el, t_fn = blocks["old_S2"]
    set_p_plain(t_title, "Supplementary Table S3. Complete Eleven-Specification Dual-Clock Difference-in-Differences Matrix (2012Q1–2026Q3)")
    r11 = t_el.findall("w:tr", NS)[11]
    set_cell_text(r11.findall("w:tc", NS)[0], "Post-ASR Post-Inventory: 2023Q1+ (Paired HAC)")
    set_p_plain(t_fn, "DOE = clinical event date; HAC = Newey–West lag-4 standard errors; REC = FDA receipt date. Post-ASR rows (last 3 rows) report primary contemporaneously paired 29-quarter calendar HAC (df = 27) estimates matching Main Table 2; legacy stacked 58-row panel HAC sensitivities yield identical point estimates with slightly wider CIs (2021Q4 P = 0.143; 2022Q3 P = 0.0004; 2023Q1 P < 0.0001). Post-ASR Post-Inventory (2023Q1+) paired-quarter geometric harm-count change ratio versus pooled LFL+FZP comparators was 0.802 (95% CI 0.686–0.938, P = 0.0075; excl. 2026Q3: 0.786, P = 0.0023; excl. 2026Q2–2026Q3: 0.778, P = 0.0014), turning null against FZP-only comparators (1.083, P = 0.221) and on FDA receipt dates (0.893, P = 0.311).")

    # Patch Old S9 -> New S4 (510k, 300-case, Tri-national) — fix A58-07, A58-08, A58-09, A58-15!
    t_title, t_el, t_fn = blocks["old_S9"]
    set_p_plain(t_title, "Supplementary Table S4. Time-Anchored 510(k) Predicate-Chain Survival Models, 300-Case Decoupled Programmatic Narrative Audit, and Tri-National Recall Synchronization")
    s4_trs = t_el.findall("w:tr", NS)
    # Header col 4: P Value / Validation Metric
    set_cell_text(s4_trs[0].findall("w:tc", NS)[3], "P Value / Validation Metric")
    # Row 7 (T9R08): Reprocessed vs OEM 510k
    set_cell_text(s4_trs[7].findall("w:tc", NS)[4], "No detectable clearance-level difference (pooled, wide CI)")
    # Row 8 (T9R09): Lineage-linkage
    set_cell_text(s4_trs[8].findall("w:tc", NS)[4], "No statistically significant recall difference by linkage status")
    # Row 10 (T9R11): Inter-Engine Reliability
    set_cell_text(s4_trs[10].findall("w:tc", NS)[3], "Gwet AC1 = 0.646 (raw 78.7%)")
    set_cell_text(s4_trs[10].findall("w:tc", NS)[4], "100% blinded to event type; Engine B fallback 0/300")
    # Row 11 (T9R12): Consensus Harm
    set_cell_text(s4_trs[11].findall("w:tc", NS)[0], "Concordant Clinical Harm Inside Sampled Malfunctions")
    set_cell_text(s4_trs[11].findall("w:tc", NS)[3], "8/8 verbatim confirmed")
    set_cell_text(s4_trs[11].findall("w:tc", NS)[4], "Equal-allocation yield; 6/190 (3.2%) single-case excl. 2 lit.")
    # Section C (T9R13-17): Tri-national + add event-level & direct-only note cleanly in rows/footnote
    set_cell_text(s4_trs[12].findall("w:tc", NS)[0], "C. Exploratory Tri-National Recall Synchronization (1:1 Within-Agency Verified, ±120 Days)")
    set_cell_text(s4_trs[13].findall("w:tc", NS)[0], "US FDA Initiation-to-Posting Interval (All Unique Events)")
    set_cell_text(s4_trs[13].findall("w:tc", NS)[4], "Range 14–1,275 days from firm initiation to public posting")
    set_cell_text(s4_trs[14].findall("w:tc", NS)[0], "Pooled International Alert vs US FDA Posting (18 Pairs / 16 Events)")
    set_cell_text(s4_trs[14].findall("w:tc", NS)[4], "16/16 unique FDA events earlier (event-level med −33.0 d, P = 0.0004; direct-only n = 12 med −34.0 d, P = 0.0005)")
    set_p_plain(t_fn, "AC1 = Gwet’s agreement coefficient; aHR = adjusted hazard ratio; CIF = cumulative incidence function; GRRAS = Guidelines for Reporting Reliability and Agreement Studies; IQR = interquartile range; NS = not statistically significant; sHR = subdistribution hazard ratio. All primary hypothesis tests are two-sided; Supplementary Figure S4B additionally plots the eighth survival model (linked-only upstream ancestor Cox aHR 1.84, P = 0.12). The exploratory unclustered stratified 1,000-permutation log-rank statistic annotated inside Supplementary Figure S4A (two-sided P = 0.029; observed Z = 2.22) is retained solely as a descriptive unclustered sensitivity reference alongside individual-level Fine–Gray sHR 1.63 (P = 0.072) and manufacturer-clustered Cox aHR 1.60 (P = 0.19).")

    # Patch Old S3 -> New S5 (Verbatim ledger of 8/192)
    t_title, t_el, t_fn = blocks["old_S3"]
    set_p_plain(t_title, "Supplementary Table S5. Complete Verbatim Adjudication Ledger of All 8/192 (4.2%) Concordant Malfunction-to-Harm Cases")
    set_p_plain(t_fn, "All 8 consensus cases independently flagged by Engine A (verbatim Event Description text) and Engine B (purged FDA IMDRF patient-problem codes; fallback rubric triggered in 0/300 sampled narratives). Cases 6 and 7 are manufacturer literature-review MDRs; excluding those 2 leaves 6/190 (3.2%, exact 95% CI 1.2%–6.7%) single-case surgical malfunction reports (6/192 [3.1%] of the original equal-allocation sample). Note that Cases 2 and 3 (GAG) describe open colectomy/bowel procedures because cohort extraction operated at the FDA product-code level.")

    # Patch Old S5 -> New S6 (18 Tri-national recall pairs) — flag exact 6 enforcement-report proxies with †!
    t_title, t_el, t_fn = blocks["old_S5"]
    set_p_plain(t_title, "Supplementary Table S6. Complete Audit Ledger of All 18 Agency-Matched Exploratory OEM-Family Tri-National Recall Pairs (16 Unique FDA Events)")
    proxy_pair_nos = {2, 3, 13, 14, 15, 16}
    s6_trs = t_el.findall("w:tr", NS)
    for row_idx in range(1, len(s6_trs)):
        if row_idx in proxy_pair_nos:
            date_cell = s6_trs[row_idx].findall("w:tc", NS)[4]
            dt_txt = p_text(date_cell)
            if "†" not in dt_txt:
                set_cell_text(date_cell, dt_txt + "†")
    set_p_plain(t_fn, "Symmetric ±120-day window around US FDA recall initiation date using one-to-one matching within each international agency across 16 unique FDA recall events (FDA events 90362 and 96750 matched once per agency); exact OEM-to-OEM (and 1 reprocessor-to-reprocessor) pairing with 0 cross-manufacturer leaks. †Denotes 6 pairs (#2, #3, #13, #14, #15, #16) where FDA enforcement report date served as a proxy for an absent FDA public posting date. Direct-posting-only sensitivity (n = 12): 12/12 earlier, median −34.0 days (IQR −50.8 to −17.0, Wilcoxon P = 0.0005). Event-level deduplicated sensitivity (n = 16 unique FDA events): 16/16 earlier, event-mean median −33.0 days (IQR −47.2 to −25.8, P = 0.0004). Negative lag indicates earlier international public disclosure.")

    # Patch Old S6 -> New S7 (26/26 parity)
    t_title, t_el, t_fn = blocks["old_S6"]
    set_p_plain(t_title, "Supplementary Table S7. Complete 26/26 Python 3.10 and R 4.5.3 Dual-Engine Cross-Verification Ledger")

    # Patch Old S7 -> New S8 (24-spec multiverse) — fix A58-03, A58-07!
    t_title, t_el, t_fn = blocks["old_S7"]
    set_p_plain(t_title, "Supplementary Table S8. Complete 24-Specification Multiverse Sensitivity Matrix Across Policy DiD, Reprocessed Energy, and 510(k) Survival")
    s8_trs = t_el.findall("w:tr", NS)
    set_cell_text(s8_trs[4].findall("w:tc", NS)[6], "No diff. pre-trend detected (Null)")
    set_cell_text(s8_trs[7].findall("w:tc", NS)[2], "Post-ASR Paired-Qtr HAC OLS DiD (Post-Inventory 2023Q1–2026Q3, DOE)")
    set_cell_text(s8_trs[8].findall("w:tc", NS)[2], "Post-ASR Post-Inventory Binom-Logit DiD (2023Q1–2026Q3, DOE)")
    set_cell_text(s8_trs[9].findall("w:tc", NS)[2], "Post-ASR Paired-Qtr Geom. Harm-Count Ratio (2023Q1–2026Q3, pooled comp.)")
    set_cell_text(s8_trs[9].findall("w:tc", NS)[3], "Geom. Ratio")
    set_cell_text(s8_trs[16].findall("w:tc", NS)[6], "No detectable pooled difference (wide CI)")
    set_p_plain(t_fn, "M05–M07 and M09 report contemporaneously paired 29-quarter calendar HAC (df = 27) estimates matching Main Table 2 and ESM Figure S2; legacy stacked 58-row HAC sensitivities yield M05 P = 0.143, M06 P = 0.0004, and M09 0.80 (0.65–0.99, P = 0.039). Late-quarter truncation sensitivities (excl. 2026Q3: M07 −6.26 pp, M09 0.786 [P = 0.0023]; excl. 2026Q2–2026Q3: M07 −6.28 pp, M09 0.778 [P = 0.0014]) remain consistent, whereas M09 attenuates to null against FZP-only comparators (1.083, P = 0.221) and on FDA receipt dates (0.893, P = 0.311).")

    # Patch Old S8 -> New S9 (Rename from Defense Matrix -> Sensitivity Analyses, Methodological Safeguards, and Study Limitations!)
    t_title, t_el, t_fn = blocks["old_S8"]
    set_p_plain(t_title, "Supplementary Table S9. Sensitivity Analyses, Methodological Safeguards, and Study Limitations")
    s9_trs = t_el.findall("w:tr", NS)
    set_cell_text(s9_trs[0].findall("w:tc", NS)[0], "Methodological Issue / Limitation")
    set_cell_text(s9_trs[0].findall("w:tc", NS)[1], "Empirical Evaluation and Interpretive Boundary")
    set_cell_text(
        s9_trs[1].findall("w:tc", NS)[1],
        "Confidential FDA ASR hid routine stapler malfunctions during 2012–2016, inflating baseline harm shares and causing full-series pre-trend failure (P = 0.0008). Primary inference is therefore anchored in 2019Q3–2026Q3 under paired 29-quarter calendar HAC, where no statistically significant differential pre-trend was detected across cutpoints (P = 0.176, 0.448, and 0.101); however, nonsignificant pre-trend tests cannot prove equivalence and delayed baselines include post-publication quarters."
    )
    set_cell_text(
        s9_trs[2].findall("w:tc", NS)[1],
        "Matched common-window decomposition (2019Q3–2022Q4 vs 2023Q1–2026Q3) shows why passive surveillance cannot establish causal operative harm reduction. Although stapler harm-report share fell 6.19 pp more than comparators (P < 0.0001) and the pooled geometric harm-count ratio was 0.802 (P = 0.0075; robust to late-quarter truncation), reclassified GAG malfunctions jumped 25.0-fold and GAG harm rose 8.0-fold consistent with cross-code reallocation, concurrent comparators fell 26.4% in harm reports, and the harm-count ratio turned null against clip-only comparators (1.083, P = 0.221) and receipt dates (0.893, P = 0.311)."
    )
    set_cell_text(
        s9_trs[3].findall("w:tc", NS)[1],
        "Device modality, clinical scope, and baseline risk differ sharply: code-level reprocessed ultrasonic shears (NLQ) showed elevated thermal-report share (OR 4.67; conditional thermal harm comparable at 26.67% vs 25.21%, P = 0.63) and blade-fracture harm odds (OR 10.89; hypothesized to reflect cyclic ultrasonic waveguide fatigue), whereas OEM-coded KNS spans full electrosurgical units/accessories with 21.79% overall harm (83.13% in oncology-explicit KNS) and 44.84% conditional thermal harm versus selected accessories in NUJ. Non-flag-Y status does not verify OEM manufacture, and mechanism queries operated at code level (95.0% NLQ and 93.8% NUJ flag-Y)."
    )
    set_cell_text(
        s9_trs[4].findall("w:tc", NS)[1],
        "Duopolistic OEM concentration widens manufacturer-clustered variance despite a ~60% directional elevation (clustered Cox aHR 1.60, P = 0.19; individual-level Fine–Gray sHR 1.63, P = 0.072 [clustered Fine–Gray sensitivity P = 0.214]; Gray’s test P = 0.148; Admin negative control sHR 1.21, P = 0.79; exploratory unclustered permutation log-rank P = 0.029 is descriptive only). Pooled reprocessed-versus-OEM clearance recall hazard (aHR 0.88, 95% CI 0.37–2.07, P = 0.76) showed no detectable difference with wide uncertainty."
    )
    set_cell_text(
        s9_trs[5].findall("w:tc", NS)[1],
        "Consistent with STROBE, RECORD, and READUS-PV, MAUDE percentages represent conditional report shares rather than surgical incidence, and 7.27% of post-2003 entries lacked in-window clinical event dates (balanced across arms). The 300-case equal-allocation audit (24 malfunctions/code; Engine B fallback 0/300) yields unweighted audit proportions (8/192 [4.2%]; 6/190 [3.2%] single-case excl. 2 literature reports) without human surgeon chart review of false negatives, and tri-national pairing (18 pairs across 16 FDA events; 6 proxies) compares public posting dates rather than direct hospital notification."
    )
    set_p_plain(t_fn, "Synthesizes sensitivity analyses, methodological safeguards, and interpretive boundaries across ASR pre-trends, matched-window non-causality, energy-modality comparisons, 510(k) uncertainty, narrative screening, and international posting lags.")

    # Now reorder the 9 table triplets strictly inside body[14..40]!
    new_order = ["old_S1", "old_S4", "old_S2", "old_S9", "old_S3", "old_S5", "old_S6", "old_S7", "old_S8"]
    # Remove all 27 elements from body
    for k in new_order:
        for el in blocks[k]:
            body.remove(el)
    # Re-insert right after child 13 (the section-break paragraph before tables)
    insert_pos = list(body).index(ch[13]) + 1
    for k in new_order:
        for el in blocks[k]:
            body.insert(insert_pos, el)
            insert_pos += 1

    # Update Supplementary Figure captions cross-references (S1, S2, S3, S4)
    # Re-fetch paras after reorder
    _, paras2, _ = get_body_paras_and_tables(root)
    for p in paras2:
        t = p_text(p)
        if t.startswith("Supplementary Figure S1."):
            set_p_plain(p, t.replace("cross-code malfunction migration into reclassified internal stapler code GAG", "malfunction surge in reclassified internal stapler code GAG consistent with cross-code reallocation"))
        elif t.startswith("Supplementary Figure S2."):
            set_p_plain(p, t.replace("paired-quarter geometric harm-count IRR 0.802", "paired-quarter geometric harm-count change ratio 0.802"))
        elif t.startswith("Supplementary Figure S3."):
            set_p_plain(p, t.replace("Minimally Invasive Surgical Instrument Ecosystem Census", "Surgical Instrument Ecosystem Census"))
        elif t.startswith("Supplementary Figure S4."):
            set_p_plain(p, t.replace("Supplementary Table S9", "Supplementary Table S4"))


# ==============================================================================
# 3. PATCH COVER_LETTER.DOCX (A58-02, A58-08, A58-09, A58-11, A58-13; AI disclosure untouched!)
# ==============================================================================
def transform_cover_letter(root: ET.Element):
    _, paras, _ = get_body_paras_and_tables(root)
    set_p_plain(paras[0], "December 26, 2026")
    set_p_plain(
        paras[2],
        f'We respectfully submit our Original Research Article entitled "{NEW_TITLE}" for consideration in Drug Safety.'
    )
    set_p_plain(
        paras[3],
        "As recently emphasized in Drug Safety (Aimer and Baldridge, 2026), post-market surveillance of high-risk medical devices faces persistent challenges from passive reporting bias, regulatory coding shifts, and fragmented international disclosure. Auditing 314,665 summed post-2003 US FDA MAUDE product-code report entries, 992 510(k) clearances (605 post-2003), 546 FDA recalls, and matched Health Canada and UK MHRA safety notices across eight disjoint surgical instrument codes—aligned with STROBE, RECORD, GRRAS, and READUS-PV transparency principles—our study separates reporting-mix discontinuities from actionable device-safety signals."
    )
    set_p_plain(
        paras[4],
        "Three findings align directly with Drug Safety’s mission in device vigilance and regulatory science. First, following termination of confidential stapler reporting, stapler harm-report share declined by 6.19 percentage points more than concurrent comparators post-2023Q1 (95% CI −8.01 to −4.37, P < 0.0001; vs −3.23 pp at October 2021 rule publication, P = 0.063, and −4.90 pp at 2022Q3, P = 0.0003), while reclassified internal stapler malfunctions rose 25.0-fold and harm rose 8.0-fold alongside a 26.4% harm-report drop in concurrent comparators—demonstrating why passive share shifts cannot prove reduced operative injury. Second, purified energy comparisons reveal modality-specific signals: reprocessed ultrasonic shears showed higher overall harm odds than OEM-coded shears (12.51% vs 4.58%; OR 2.98, P < 0.0001; thermal-report share OR 4.67; blade-fracture harm OR 10.89), whereas reprocessed electrosurgery showed lower harm odds than high-baseline OEM systems (13.88% vs 21.79%; OR 0.58, P < 0.0001). Third, decoupled programmatic screening found concordant evidence of clinical harm in 4.2% (8/192; 6/190 [3.2%] single-case) of sampled coded malfunctions, and all 18 agency-matched Health Canada and UK MHRA alerts across 16 unique FDA recall events preceded US FDA public posting by a median of 33.0 days (34.0 days in direct-posting pairs). Supplementary 510(k) predicate-chain survival models were statistically non-significant under unified two-sided regression."
    )
    # paras[5] originality & subscription model untouched; paras[6] AI disclosure untouched!


# ==============================================================================
# 4. PATCH TITLE_PAGE.DOCX (Submit only)
# ==============================================================================
def transform_title_page(root: ET.Element):
    _, paras, _ = get_body_paras_and_tables(root)
    set_p_plain(paras[0], NEW_TITLE)
    set_p_plain(
        paras[9],
        f"Manuscript Counts: Abstract: {COUNTS['abstract']} words; Key Points: {COUNTS['key_points']} words (3 bullets); Main Text: {COUNTS['main_text']:,} words; Tables: 2 main, 9 supplementary; Figures: 3 main, 4 supplementary; References: 58."
    )


# ==============================================================================
# 5. PATCH STROBE_RECORD_GRRAS_CHECKLISTS.DOCX
# ==============================================================================
def transform_checklists(root: ET.Element):
    _, paras, tbls = get_body_paras_and_tables(root)
    set_p_plain(paras[1], NEW_TITLE)
    set_p_plain(
        paras[2],
        f"Authors: Zhangyuan Gu, Peizhen Wen, Yongwei Lu, Guangfu Hu, and Cheng Wang | Target Journal: Drug Safety | Abstract: {COUNTS['abstract']} words; Main Text: {COUNTS['main_text']:,} words; 2 Main Tables, 3 Main Figures, 9 Supplementary Tables, 4 Supplementary Figures | Corresponding Author: Zhangyuan Gu, M.D. (guzhangyuan1995@163.com; ORCID: 0009-0007-0185-455X)"
    )
    # Table C1 updates (sync renumbered ESM Tables S1..S9 and exact word counts)
    c1 = tbls[0].findall("w:tr", NS)
    set_cell_text(c1[1].findall("w:tc", NS)[2], f"Title Page & Structured Abstract ({COUNTS['abstract']} words, 5 Drug Safety headings + 3 Key Points): identifies observational device-vigilance cohort, paired-quarter DiD, eight FDA codes, and key estimates.")
    set_cell_text(c1[3].findall("w:tc", NS)[2], "Methods (Study Design): 24-year open public regulatory surveillance (2003–2026; openFDA extraction Dec 14, 2026; quarterly DiD 2012Q1–2026Q3; censoring Dec 11, 2026).")
    set_cell_text(c1[5].findall("w:tc", NS)[2], "Methods & ESM Methods: openFDA, Federal Register, CC-BY-4.0 choiben314/510k-lineage citation graph, GOV.UK MHRA, Health Canada; non-flag-Y OEM vs flag-Y reprocessed definitions; dual clinical/receipt clocks.")
    set_cell_text(c1[6].findall("w:tc", NS)[2], "Methods & ESM Table S9: ASR pre-trend diagnosis + post-ASR era (2019Q3–2026Q3), late-quarter truncation sensitivity, GAG reallocation decomposition, litigation audit (1.44%), zero-leakage survival timing, Admin negative controls.")
    set_cell_text(c1[7].findall("w:tc", NS)[2], "Methods & Table 1: Complete per-code census (314,665 summed post-2003 entries; 291,785 [92.7%] with valid post-2003 event dates; 992 510(k)s [605 post-2003]; 546 recalls).")
    set_cell_text(c1[8].findall("w:tc", NS)[2], "Methods & ESM Table S7: Contemporaneously paired 29-quarter Newey–West HAC lag-4 OLS, binomial-logit & paired geometric count ratios, clustered Cox, Fine–Gray, AG, TV; 26/26 Python 3.10 & R 4.5.3 exact parity.")
    set_cell_text(c1[9].findall("w:tc", NS)[2], "Results, Table 1, ESM Table S2 & ESM Figures S1/S3: complete code-level census, oncology-explicit stratification, recall root-cause taxonomy.")
    set_cell_text(c1[10].findall("w:tc", NS)[2], "Results, Tables 1–2, Figures 1–3, ESM Tables S2–S8 & ESM Figures S1–S4: 11 DiD models, matched-window decomposition, 16 2×2 contrasts, 8 survival models, and 24-specification multiverse.")
    set_cell_text(c1[11].findall("w:tc", NS)[2], "Discussion & ESM Table S9: absent procedural denominators, non-causal reporting-mix framing, DOE eligibility, HTTP 401 historical ASR boundaries, equal-allocation programmatic narrative screening, OEM clustering, exploratory agency-matched recall pairing.")

    # Table C2 (GRRAS)
    c2 = tbls[1].findall("w:tr", NS)
    set_cell_text(c2[2].findall("w:tc", NS)[2], "Methods: deterministic fixed-seed, equal-allocation stratified sample (n = 300 from 9,552 primary-coded narratives, 2014–2026: 192 Malfunctions + 108 Injuries/Deaths).")
    set_cell_text(c2[3].findall("w:tc", NS)[2], "Methods: two strictly decoupled programmatic engines (Engine A verbatim Event Description text vs Engine B purged IMDRF patient-problem & device-problem codes; fallback 0/300), both blinded to FDA event type.")
    set_cell_text(c2[4].findall("w:tc", NS)[2], "Methods & ESM Table S4: Cohen’s κ (95% CI), raw agreement %, paradox-resistant Gwet’s AC1, and exact Clopper–Pearson 95% CIs, cross-verified in Python and R.")
    set_cell_text(c2[5].findall("w:tc", NS)[2], "Results, Figure 3A, ESM Table S4 & ESM Table S5: Harm κ = 0.484 (AC1 = 0.646), Mechanism κ = 0.466 (AC1 = 0.540); 8/192 (4.2%) equal-allocation yield (6/190 [3.2%] single-case excl. 2 literature MDRs), all 8 verbatim in ESM Table S5.")

    # Table C3 (READUS-PV)
    c3 = tbls[2].findall("w:tr", NS)
    set_cell_text(c3[2].findall("w:tc", NS)[2], "Methods, Results, Table 1, ESM Table S2")
    set_cell_text(c3[3].findall("w:tc", NS)[1], "Concurrent surgical comparators (LFL+FZP), single-comparator sensitivities (LFL, FZP, KNS), dual clinical/receipt clocks, late-quarter truncation, and ASR pre-trend diagnostics.")
    set_cell_text(c3[3].findall("w:tc", NS)[2], "Methods, Table 2, ESM Table S3")
    set_cell_text(c3[4].findall("w:tc", NS)[2], "Abstract, Key Points, Table 2 (Section C), Discussion, Conclusion, ESM Table S9")


def main():
    # 1. Manuscript (Master + Submit)
    ms_master = patch_docx(SNAP / "Manuscript.docx", transform_manuscript)
    ms_submit = add_line_numbers_only(ms_master)
    (MASTER / "Manuscript.docx").write_bytes(ms_master)
    (SUBMIT / "Manuscript.docx").write_bytes(ms_submit)
    print(f"Wrote Manuscript.docx: Master={len(ms_master):,} B, Submit={len(ms_submit):,} B | Counts={COUNTS}")

    # 2. Supplementary Material (Master == Submit Electronic_Supplementary_Material.docx)
    supp_bytes = patch_docx(SNAP / "Supplementary_Material.docx", transform_supplementary)
    (MASTER / "Supplementary_Material.docx").write_bytes(supp_bytes)
    (SUBMIT / "Electronic_Supplementary_Material.docx").write_bytes(supp_bytes)
    print(f"Wrote Supplementary_Material.docx == Electronic_Supplementary_Material.docx: {len(supp_bytes):,} B")

    # 3. Cover Letter (Master == Submit)
    cl_bytes = patch_docx(SNAP / "Cover_Letter.docx", transform_cover_letter)
    (MASTER / "Cover_Letter.docx").write_bytes(cl_bytes)
    (SUBMIT / "Cover_Letter.docx").write_bytes(cl_bytes)
    print(f"Wrote Cover_Letter.docx (Master == Submit): {len(cl_bytes):,} B")

    # 4. Title Page (Submit only)
    tp_bytes = patch_docx(SNAP / "Title_Page.docx", transform_title_page)
    (SUBMIT / "Title_Page.docx").write_bytes(tp_bytes)
    print(f"Wrote Title_Page.docx (Submit): {len(tp_bytes):,} B")

    # 5. Checklists (Master == Submit)
    chk_bytes = patch_docx(SNAP / "STROBE_RECORD_GRRAS_Checklists.docx", transform_checklists)
    (MASTER / "STROBE_RECORD_GRRAS_Checklists.docx").write_bytes(chk_bytes)
    (SUBMIT / "STROBE_RECORD_GRRAS_Checklists.docx").write_bytes(chk_bytes)
    print(f"Wrote STROBE_RECORD_GRRAS_Checklists.docx (Master == Submit): {len(chk_bytes):,} B")


if __name__ == "__main__":
    main()
