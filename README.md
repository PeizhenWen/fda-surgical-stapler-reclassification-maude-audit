# Post-Market Reporting After FDA Surgical Stapler Reclassification, Reprocessed Energy-Device Safety Signals, and Tri-National Recall Timing (2003–2026)

Reproducible Python (3.10) and R (4.5.3) data-acquisition scripts, dual-clock difference-in-differences (with quasibinomial overdispersion correction, paired-difference pre-trends, clean-baseline event-study, Kitagawa decomposition, and 2024 VMSR sensitivity checks), flag-purified and structured IMDRF energy-device contrasts, decoupled 300-case narrative reliability audit, same-manufacturer/entity model-line tri-national recall synchronization, supplementary time-anchored 510(k) survival models, figure-generation code, and aggregate regulatory summary outputs.

## Contents

### `code/`
- `code/01a_download_openfda_and_lineage.py` — openFDA MAUDE, 510(k), recall, Federal Register, and 510(k) lineage extraction
- `code/01b_download_narratives_and_intl.py` — Stratified MAUDE narrative corpus, verified Health Canada recalls (original published dates), and UK MHRA surgical Field Safety Notices
- `code/02_analyze_surgical_devices.py` — Primary dual-clock DiD, quasibinomial overdispersion, 2x2 energy contrasts, 510(k) survival, decoupled IMDRF 300-case audit, and tri-national pairing
- `code/02b_r_crossverify.R` — Independent R 4.5.3 cross-verification across 30 prespecified estimands (`max |Delta| = 8.02e-8`)
- `code/02c_matched_window_and_perm_audit.py` — Matched common-window count decomposition and exploratory permutation sensitivity
- `code/02d_event_date_and_truncation_audit.py` — Event-date eligibility and late-quarter reporting-delay truncation checks
- `code/02e_kitagawa_imdrf_and_audit_sensitivities.py` — Kitagawa/Oaxaca decomposition, clean-baseline event study, 2024 VMSR exclusions, full-census strict thermal & IMDRF contrasts, known-harm sensitivity, and volume-weighted audit projections
- `code/04_make_publication_figures.py` — Vector PDF main figures (Figures 1–3) and 300-DPI supplementary figures (Figures S1–S4)

### `results/`
- `results/master_results.json`
- `results/matched_window_and_perm.json`
- `results/event_date_and_truncation_audit.json`
- `results/kitagawa_imdrf_and_audit_sensitivities.json`
- `results/r_crossverify.json`
- `results/surgical_2x2_contrasts.csv`
- `results/surgical_300case_adjudication.csv`
- `results/surgical_510k_ag_recurrent.csv`
- `results/surgical_510k_survival.csv`
- `results/surgical_510k_tv_direct.csv`
- `results/surgical_did_quarterly_panel.csv`
- `results/surgical_trinational_pairs.csv`

### `environment/`
- `environment/python_environment.txt`
- `environment/r_session_info.txt`
- `environment/manifest_sha256.json`

## Reproduction

1. Install Python (3.10) and R (4.5.3) dependencies recorded in `environment/python_environment.txt` and `environment/r_session_info.txt`.
2. Execute `code/01a_download_openfda_and_lineage.py` and `code/01b_download_narratives_and_intl.py` to fetch public open-access records from openFDA, Federal Register, UK GOV.UK, and Health Canada portals.
3. Execute `code/02_analyze_surgical_devices.py` (which invokes `code/02b_r_crossverify.R`), followed by `code/02c_*.py`, `code/02d_*.py`, and `code/02e_*.py` to regenerate all aggregate outputs in `results/` with 30/30 Python–R parity.
4. Execute `code/04_make_publication_figures.py` to reproduce all publication figures.
5. Verify cryptographic digests against `environment/manifest_sha256.json`.
