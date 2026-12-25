# FDA Class I-to-II Surgical Stapler Reclassification Reporting Discontinuity, Reprocessed Versus Original-Equipment Energy Thermal Safety, and Tri-National Recall Disclosure Lag Across Minimally Invasive Surgery (2003–2026)

Reproducible Python and R analysis scripts, dual-clock difference-in-differences, permutation and matched-window sensitivity audits, figure-generation code, and frozen aggregate regulatory summary tables evaluating FDA surgical stapler reclassification reporting discontinuity, reprocessed versus original-equipment energy device thermal safety, and tri-national recall disclosure lag using openFDA MAUDE, 510(k), recall, UK MHRA, and Health Canada open datasets.

## Contents

### `code/`
- `code/01a_download_openfda_and_lineage.py`
- `code/01b_download_narratives_and_intl.py`
- `code/02_analyze_p12.py`
- `code/02b_r_p12_crossverify.R`
- `code/02c_matched_window_and_perm_audit.py`
- `code/04_make_figures.py`
- `code/04b_make_fig1_reporting_discontinuity.py`

### `results/`
- `results/master_results.json`
- `results/matched_window_and_perm.json`
- `results/p12_2x2_contrasts.csv`
- `results/p12_300case_adjudication.csv`
- `results/p12_510k_ag_recurrent.csv`
- `results/p12_510k_survival.csv`
- `results/p12_510k_tv_direct.csv`
- `results/p12_did_quarterly_panel.csv`
- `results/p12_trinational_pairs.csv`
- `results/r_crossverify_p12.json`

### `environment/`
- `environment/python_environment.txt`
- `environment/r_session_info.txt`
- `environment/manifest_sha256.json`

## Reproduction

1. Install the Python (3.10) and R (4.5.3) package dependencies recorded in `environment/python_environment.txt` and `environment/r_session_info.txt`.
2. Run the data acquisition script(s) (`code/01*.py`) to retrieve the open-access public datasets from their authoritative upstream portals.
3. Execute the primary analytical script(s) (`code/02*.py`) and independent R cross-verification script(s) (`code/02*.R`) to regenerate the aggregate summary outputs in `results/`.
4. Execute the publication figure script(s) (`code/04*.py`) to reproduce the vector figures.
5. Verify file integrity of all scripts and frozen summary outputs against `environment/manifest_sha256.json`.
