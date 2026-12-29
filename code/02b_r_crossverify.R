#!/usr/bin/env Rscript
# Independent R 4.5.3 Dual-Engine Cross-Verification — Surgical Device Vigilance Audit (SURG)
# Cross-verifies:
#   1. Quarterly Dual-Clock DiD (OLS + Newey-West HAC lag-4 & Binomial Logit GLM + Pre-Trend Wald)
#   2. OEM vs Reprocessed Energy & Oncology-Explicit Stapler Exact Fisher/Logit ORs
#   3. Time-Anchored 510(k) Predicate Survival (Cox PH clustered, Fine-Gray crr + cuminc High-Risk vs Admin,
#      Andersen-Gill Recurrent, Time-Varying Direct Predicate High-Risk vs Admin, Reprocessed vs OEM)
#   4. 300-Case Strictly Decoupled Programmatic Audit (Cohen's kappa & Gwet's AC1)
#   5. Strict 1:1 OEM Tri-National Disclosure Lag Wilcoxon Signed-Rank Tests

suppressPackageStartupMessages({
  library(jsonlite)
  library(survival)
  library(cmprsk)
  library(sandwich)
  library(lmtest)
})

args <- commandArgs(trailingOnly = TRUE)
res_dir <- if (length(args) >= 1) args[1] else "."
ver_dir <- if (length(args) >= 2) args[2] else res_dir

# Save R session info manifest
si_path <- file.path(ver_dir, "r_session_info.txt")
writeLines(capture.output(sessionInfo()), si_path)

out <- list()

# ------------------------------------------------------------------
# 1. Quarterly Dual-Clock DiD (Newey-West HAC lag-4 + Binomial GLM)
# ------------------------------------------------------------------
did_path <- file.path(res_dir, "surgical_did_quarterly_panel.csv")
did_df <- read.csv(did_path, stringsAsFactors = FALSE)

run_did_suite <- function(df_sub) {
  df_sub$period <- factor(df_sub$period, levels = c("pre_asr", "transition", "post_c2"))
  # OLS + Newey-West HAC lag 4 (matching statsmodels HAC maxlags=4)
  m_ols <- lm(harm_pct ~ treat * period, data = df_sub)
  vc_hac <- NeweyWest(m_ols, lag = 4, prewhite = FALSE, adjust = TRUE)
  ct_hac <- coeftest(m_ols, vcov. = vc_hac)

  # Binomial Logit GLM (exact event-weighted) + Quasibinomial overdispersion correction
  m_bin <- glm(cbind(harm, total - harm) ~ treat * period, family = binomial(link = "logit"), data = df_sub)
  sm_bin <- summary(m_bin)$coefficients
  m_qb <- glm(cbind(harm, total - harm) ~ treat * period, family = quasibinomial(link = "logit"), data = df_sub)
  sm_qb_obj <- summary(m_qb)
  sm_qb <- sm_qb_obj$coefficients

  # Pre-trend parallel trends test (stacked + paired-difference lag-4 HAC)
  pre_df <- df_sub[df_sub$period == "pre_asr", ]
  m_pre <- lm(harm_pct ~ treat * q_idx, data = pre_df)
  vc_pre <- NeweyWest(m_pre, lag = 4, prewhite = FALSE, adjust = TRUE)
  ct_pre <- coeftest(m_pre, vcov. = vc_pre)
  pre_t <- pre_df[pre_df$treat == 1, c("quarter", "q_idx", "harm_pct")]
  pre_c <- pre_df[pre_df$treat == 0, c("quarter", "harm_pct")]
  pre_mg <- merge(pre_t, pre_c, by = "quarter", suffixes = c("_t", "_c"))
  pre_mg <- pre_mg[order(pre_mg$q_idx), ]
  pre_mg$diff_pct <- pre_mg$harm_pct_t - pre_mg$harm_pct_c
  m_pre_pair <- lm(diff_pct ~ q_idx, data = pre_mg)
  ct_pre_pair <- coeftest(m_pre_pair, vcov. = NeweyWest(m_pre_pair, lag = 4, prewhite = FALSE, adjust = TRUE))

  # Log Malfunction volume DiD (quantifies ASR unmasking cliff)
  df_sub$log_malf <- log(pmax(df_sub$Malfunction, 1))
  m_vol <- lm(log_malf ~ treat * period, data = df_sub)
  vc_vol <- NeweyWest(m_vol, lag = 4, prewhite = FALSE, adjust = TRUE)
  ct_vol <- coeftest(m_vol, vcov. = vc_vol)

  # Log Serious Harm count DiD (tests whether ABSOLUTE harm counts fell vs denominator dilution!)
  df_sub$log_harm <- log(pmax(df_sub$harm, 1))
  m_hc <- lm(log_harm ~ treat * period, data = df_sub)
  vc_hc <- NeweyWest(m_hc, lag = 4, prewhite = FALSE, adjust = TRUE)
  ct_hc <- coeftest(m_hc, vcov. = vc_hc)

  get_row <- function(ct, nm) {
    if (!(nm %in% rownames(ct))) return(list(est = NA_real_, se = NA_real_, p = NA_real_))
    list(est = unname(ct[nm, 1]), se = unname(ct[nm, 2]), p = unname(ct[nm, 4]))
  }
  get_bin <- function(sm, sm_q, disp, df_r, nm) {
    if (!(nm %in% rownames(sm))) return(list(log_or = NA_real_, or = NA_real_, se = NA_real_, p = NA_real_))
    est <- unname(sm[nm, 1]); se <- unname(sm[nm, 2])
    se_q <- unname(sm_q[nm, 2]); p_q <- unname(sm_q[nm, 4]); tc <- qt(0.975, df = df_r)
    list(log_or = est, or = exp(est), ci_low = exp(est - 1.96 * se), ci_high = exp(est + 1.96 * se), se = se, p = unname(sm[nm, 4]),
         qb_dispersion = disp, qb_se = se_q, qb_ci_low = exp(est - tc * se_q), qb_ci_high = exp(est + tc * se_q), qb_p = p_q)
  }

  list(
    n_obs = nrow(df_sub),
    ols_hac_trans = get_row(ct_hac, "treat:periodtransition"),
    ols_hac_post = get_row(ct_hac, "treat:periodpost_c2"),
    ols_hac_treat_base = get_row(ct_hac, "treat"),
    binom_trans = get_bin(sm_bin, sm_qb, sm_qb_obj$dispersion, m_qb$df.residual, "treat:periodtransition"),
    binom_post = get_bin(sm_bin, sm_qb, sm_qb_obj$dispersion, m_qb$df.residual, "treat:periodpost_c2"),
    pretrend_interaction = get_row(ct_pre, "treat:q_idx"),
    pretrend_paired_hac = get_row(ct_pre_pair, "q_idx"),
    log_malf_trans = get_row(ct_vol, "treat:periodtransition"),
    log_malf_post = get_row(ct_vol, "treat:periodpost_c2"),
    log_harm_trans = get_row(ct_hc, "treat:periodtransition"),
    log_harm_post = get_row(ct_hc, "treat:periodpost_c2")
  )
}

out$did <- list()
for (spec_name in unique(did_df$spec)) {
  sub <- did_df[did_df$spec == spec_name, ]
  # Handle 2-period post-ASR clean-baseline specs cleanly
  if (!("transition" %in% unique(sub$period))) {
    sub$period <- factor(sub$period, levels = c("pre_policy", "post_policy"))
    m_ols <- lm(harm_pct ~ treat * period, data = sub)
    ct_hac <- coeftest(m_ols, vcov. = NeweyWest(m_ols, lag = 4, prewhite = FALSE, adjust = TRUE))
    m_bin <- glm(cbind(harm, total - harm) ~ treat * period, family = binomial(), data = sub)
    sm_bin <- summary(m_bin)$coefficients
    m_qb <- glm(cbind(harm, total - harm) ~ treat * period, family = quasibinomial(), data = sub)
    sm_qb_obj <- summary(m_qb)
    sm_qb <- sm_qb_obj$coefficients
    pre_s <- sub[sub$period == "pre_policy", ]
    m_pre <- lm(harm_pct ~ treat * q_idx, data = pre_s)
    ct_pre <- coeftest(m_pre, vcov. = NeweyWest(m_pre, lag = 4, prewhite = FALSE, adjust = TRUE))
    pre_t <- pre_s[pre_s$treat == 1, c("quarter", "q_idx", "harm_pct")]
    pre_c <- pre_s[pre_s$treat == 0, c("quarter", "harm_pct")]
    pre_mg <- merge(pre_t, pre_c, by = "quarter", suffixes = c("_t", "_c"))
    pre_mg <- pre_mg[order(pre_mg$q_idx), ]
    pre_mg$diff_pct <- pre_mg$harm_pct_t - pre_mg$harm_pct_c
    m_pre_pair <- lm(diff_pct ~ q_idx, data = pre_mg)
    ct_pre_pair <- coeftest(m_pre_pair, vcov. = NeweyWest(m_pre_pair, lag = 4, prewhite = FALSE, adjust = TRUE))
    sub$log_harm <- log(pmax(sub$harm, 1))
    m_hc <- lm(log_harm ~ treat * period, data = sub)
    ct_hc <- coeftest(m_hc, vcov. = NeweyWest(m_hc, lag = 4, prewhite = FALSE, adjust = TRUE))
    est_b <- unname(sm_bin["treat:periodpost_policy", 1]); se_b <- unname(sm_bin["treat:periodpost_policy", 2])
    se_q <- unname(sm_qb["treat:periodpost_policy", 2]); p_q <- unname(sm_qb["treat:periodpost_policy", 4])
    tc <- qt(0.975, df = m_qb$df.residual)
    out$did[[spec_name]] <- list(
      n_obs = nrow(sub),
      ols_hac_post = list(est = unname(ct_hac["treat:periodpost_policy", 1]), se = unname(ct_hac["treat:periodpost_policy", 2]), p = unname(ct_hac["treat:periodpost_policy", 4])),
      binom_post = list(log_or = est_b, or = exp(est_b), ci_low = exp(est_b - 1.96 * se_b), ci_high = exp(est_b + 1.96 * se_b), se = se_b, p = unname(sm_bin["treat:periodpost_policy", 4]),
                        qb_dispersion = sm_qb_obj$dispersion, qb_se = se_q, qb_ci_low = exp(est_b - tc * se_q), qb_ci_high = exp(est_b + tc * se_q), qb_p = p_q),
      pretrend_interaction = list(est = unname(ct_pre["treat:q_idx", 1]), se = unname(ct_pre["treat:q_idx", 2]), p = unname(ct_pre["treat:q_idx", 4])),
      pretrend_paired_hac = list(est = unname(ct_pre_pair["q_idx", 1]), se = unname(ct_pre_pair["q_idx", 2]), p = unname(ct_pre_pair["q_idx", 4])),
      log_harm_post = list(est = unname(ct_hc["treat:periodpost_policy", 1]), se = unname(ct_hc["treat:periodpost_policy", 2]), p = unname(ct_hc["treat:periodpost_policy", 4]))
    )
  } else {
    out$did[[spec_name]] <- run_did_suite(sub)
  }
}

# ------------------------------------------------------------------
# 2. 2x2 Contingency Exact Fisher & Logit ORs (OEM vs Reprocessed, etc.)
# ------------------------------------------------------------------
c2_path <- file.path(res_dir, "surgical_2x2_contrasts.csv")
c2_df <- read.csv(c2_path, stringsAsFactors = FALSE)
out$contrasts_2x2 <- list()
for (i in seq_len(nrow(c2_df))) {
  nm <- c2_df$name[i]
  a <- c2_df$a[i]; b <- c2_df$b[i]; c_ <- c2_df$c[i]; d <- c2_df$d[i]
  mat <- matrix(c(a, b, c_, d), nrow = 2, byrow = TRUE)
  ft <- fisher.test(mat)
  # Unconditional MLE logit OR
  g_df <- data.frame(y = c(a, c_), n_no = c(b, d), grp = c(1, 0))
  gm <- glm(cbind(y, n_no) ~ grp, family = binomial(), data = g_df)
  co <- summary(gm)$coefficients["grp", ]
  out$contrasts_2x2[[nm]] <- list(
    fisher_or = unname(ft$estimate),
    fisher_p = unname(ft$p.value),
    logit_or = exp(unname(co[1])),
    logit_ci_low = exp(unname(co[1] - 1.96 * co[2])),
    logit_ci_high = exp(unname(co[1] + 1.96 * co[2])),
    logit_p = unname(co[4])
  )
}

# ------------------------------------------------------------------
# 3. Time-Anchored 510(k) Predicate Survival (Cox, Fine-Gray, AG, TV)
# ------------------------------------------------------------------
surv_path <- file.path(res_dir, "surgical_510k_survival.csv")
sdf <- read.csv(surv_path, stringsAsFactors = FALSE)
sdf$code_grp <- factor(ifelse(sdf$product_code %in% c("GDW", "GAG"), "GDW_GAG", sdf$product_code))
sdf$product_code <- factor(sdf$product_code)
sdf$mfr_norm <- factor(sdf$mfr_norm)

extract_cox <- function(fit, term) {
  sm <- summary(fit)
  co <- sm$coefficients
  ci <- sm$conf.int
  if (!(term %in% rownames(co))) return(NULL)
  pcol <- if ("Pr(>|z|)" %in% colnames(co)) "Pr(>|z|)" else ncol(co)
  secol <- if ("robust se" %in% colnames(co)) "robust se" else "se(coef)"
  list(
    n = fit$n,
    events = fit$nevent,
    coef = unname(co[term, "coef"]),
    hr = unname(ci[term, "exp(coef)"]),
    ci_low = unname(ci[term, "lower .95"]),
    ci_high = unname(ci[term, "upper .95"]),
    se = unname(co[term, secol]),
    p = unname(co[term, pcol])
  )
}

# Baseline Direct & Multi-Gen Ancestor Cox (manufacturer-clustered SEs, adjusted for code_grp [GDW+GAG pooled to eliminate zero-event separation] + year)
cox_direct_adj <- coxph(Surv(time_years, event_any) ~ direct_recalled_prior + code_grp + dec_year_c, data = sdf, cluster = mfr_norm, ties = "efron")
cox_anc_adj <- coxph(Surv(time_years, event_any) ~ anc_recalled_prior + code_grp + dec_year_c, data = sdf, cluster = mfr_norm, ties = "efron")
cox_anc_unadj <- coxph(Surv(time_years, event_any) ~ anc_recalled_prior, data = sdf, cluster = mfr_norm, ties = "efron")
cox_direct_unadj <- coxph(Surv(time_years, event_any) ~ direct_recalled_prior, data = sdf, cluster = mfr_norm, ties = "efron")

# Linked-only sensitivity
sdf_lk <- sdf[sdf$has_lineage == 1, ]
cox_direct_lk <- coxph(Surv(time_years, event_any) ~ direct_recalled_prior + code_grp + dec_year_c, data = sdf_lk, cluster = mfr_norm, ties = "efron")
cox_anc_lk <- coxph(Surv(time_years, event_any) ~ anc_recalled_prior + code_grp + dec_year_c, data = sdf_lk, cluster = mfr_norm, ties = "efron")

# Lineage linkage bias check
cox_link_bias <- coxph(Surv(time_years, event_any) ~ has_lineage + code_grp + dec_year_c, data = sdf, cluster = mfr_norm, ties = "efron")

# Class I only
cox_direct_c1 <- tryCatch(
  coxph(Surv(time_c1_years, event_c1) ~ direct_recalled_prior + dec_year_c, data = sdf, cluster = mfr_norm, ties = "efron"),
  error = function(e) NULL
)
cox_anc_c1 <- tryCatch(
  coxph(Surv(time_c1_years, event_c1) ~ anc_recalled_prior + dec_year_c, data = sdf, cluster = mfr_norm, ties = "efron"),
  error = function(e) NULL
)

# Reprocessed (NLQ+NUJ) vs OEM Energy (LFL+KNS) 510(k) recall survival
sdf_en <- sdf[sdf$product_code %in% c("LFL", "KNS", "NLQ", "NUJ"), ]
sdf_en$is_reproc <- ifelse(sdf_en$product_code %in% c("NLQ", "NUJ"), 1, 0)
sdf_en$is_elec <- ifelse(sdf_en$product_code %in% c("KNS", "NUJ"), 1, 0)
cox_reproc_510k <- coxph(Surv(time_years, event_any) ~ is_reproc + is_elec + dec_year_c, data = sdf_en, cluster = mfr_norm, ties = "efron")

# Fine-Gray Competing Risks: 1 = High-Clinical-Risk Recall, 2 = Administrative/Labeling Recall, 0 = Censored
run_fg <- function(df_in, exp_col, failcode) {
  X <- model.matrix(as.formula(paste0("~ ", exp_col, " + dec_year_c + code_grp")), data = df_in)[, -1, drop = FALSE]
  fit <- crr(df_in$time_cr_years, df_in$status_cr, X, failcode = failcode, cencode = 0)
  sm <- summary(fit)
  co <- sm$coef[exp_col, ]
  ci <- sm$conf.int[exp_col, ]
  # Gray's test & 5-yr / 10-yr CIF
  ci_fit <- cuminc(df_in$time_cr_years, df_in$status_cr, group = df_in[[exp_col]], cencode = 0)
  tp <- timepoints(ci_fit, times = c(5, 10))$est
  gray_p <- unname(ci_fit$Tests[as.character(failcode), "pv"])
  r0 <- paste0("0 ", failcode); r1 <- paste0("1 ", failcode)
  list(
    shr = unname(ci["exp(coef)"]),
    ci_low = unname(ci["2.5%"]),
    ci_high = unname(ci["97.5%"]),
    se = unname(co["se(coef)"]),
    p = unname(co["p-value"]),
    gray_p = gray_p,
    cif5_unexp = if (r0 %in% rownames(tp)) unname(tp[r0, "5"]) else NA_real_,
    cif5_exp = if (r1 %in% rownames(tp)) unname(tp[r1, "5"]) else NA_real_,
    cif10_unexp = if (r0 %in% rownames(tp)) unname(tp[r0, "10"]) else NA_real_,
    cif10_exp = if (r1 %in% rownames(tp)) unname(tp[r1, "10"]) else NA_real_
  )
}

fg_anc_hr <- tryCatch(run_fg(sdf, "anc_recalled_prior", 1), error = function(e) list(error = conditionMessage(e)))
fg_anc_admin <- tryCatch(run_fg(sdf, "anc_recalled_prior", 2), error = function(e) list(error = conditionMessage(e)))
fg_dir_hr <- tryCatch(run_fg(sdf, "direct_recalled_prior", 1), error = function(e) list(error = conditionMessage(e)))
fg_dir_admin <- tryCatch(run_fg(sdf, "direct_recalled_prior", 2), error = function(e) list(error = conditionMessage(e)))

# Andersen-Gill Recurrent Events
ag_df <- read.csv(file.path(res_dir, "surgical_510k_ag_recurrent.csv"), stringsAsFactors = FALSE)
ag_df$code_grp <- factor(ifelse(ag_df$product_code %in% c("GDW", "GAG"), "GDW_GAG", ag_df$product_code))
ag_df$mfr_norm <- factor(ag_df$mfr_norm)
ag_dir <- coxph(Surv(tstart, tstop, status) ~ direct_recalled_prior + code_grp + dec_year_c, data = ag_df, cluster = mfr_norm, ties = "efron")
ag_anc <- coxph(Surv(tstart, tstop, status) ~ anc_recalled_prior + code_grp + dec_year_c, data = ag_df, cluster = mfr_norm, ties = "efron")

# Time-Varying Direct-Predicate Recall (High-Risk vs Admin)
tv_df <- read.csv(file.path(res_dir, "surgical_510k_tv_direct.csv"), stringsAsFactors = FALSE)
tv_df$code_grp <- factor(ifelse(tv_df$product_code %in% c("GDW", "GAG"), "GDW_GAG", tv_df$product_code))
tv_df$mfr_norm <- factor(tv_df$mfr_norm)
tv_hr <- coxph(Surv(tstart, tstop, status_hr) ~ tv_pred_recalled + code_grp + dec_year_c, data = tv_df, cluster = mfr_norm, ties = "efron")
tv_adm <- tryCatch(
  coxph(Surv(tstart, tstop, status_adm) ~ tv_pred_recalled + dec_year_c, data = tv_df, cluster = mfr_norm, ties = "efron"),
  error = function(e) NULL
)

out$survival <- list(
  cox_direct_adj = extract_cox(cox_direct_adj, "direct_recalled_prior"),
  cox_direct_unadj = extract_cox(cox_direct_unadj, "direct_recalled_prior"),
  cox_anc_adj = extract_cox(cox_anc_adj, "anc_recalled_prior"),
  cox_anc_unadj = extract_cox(cox_anc_unadj, "anc_recalled_prior"),
  cox_direct_linked = extract_cox(cox_direct_lk, "direct_recalled_prior"),
  cox_anc_linked = extract_cox(cox_anc_lk, "anc_recalled_prior"),
  cox_linkage_bias = extract_cox(cox_link_bias, "has_lineage"),
  cox_direct_c1 = if (!is.null(cox_direct_c1)) extract_cox(cox_direct_c1, "direct_recalled_prior") else NULL,
  cox_anc_c1 = if (!is.null(cox_anc_c1)) extract_cox(cox_anc_c1, "anc_recalled_prior") else NULL,
  cox_reproc_510k = extract_cox(cox_reproc_510k, "is_reproc"),
  fg_anc_highrisk = fg_anc_hr,
  fg_anc_admin = fg_anc_admin,
  fg_dir_highrisk = fg_dir_hr,
  fg_dir_admin = fg_dir_admin,
  ag_direct = extract_cox(ag_dir, "direct_recalled_prior"),
  ag_anc = extract_cox(ag_anc, "anc_recalled_prior"),
  tv_direct_highrisk = extract_cox(tv_hr, "tv_pred_recalled"),
  tv_direct_admin = if (!is.null(tv_adm)) extract_cox(tv_adm, "tv_pred_recalled") else NULL
)

# ------------------------------------------------------------------
# 4. 300-Case Decoupled Programmatic Audit: Cohen's kappa & Gwet's AC1
# ------------------------------------------------------------------
aud_df <- read.csv(file.path(res_dir, "surgical_300case_adjudication.csv"), stringsAsFactors = FALSE)
calc_kappa_ac1 <- function(a, b) {
  lvls <- sort(unique(c(as.character(a), as.character(b))))
  tab <- table(factor(as.character(a), levels = lvls), factor(as.character(b), levels = lvls))
  n <- sum(tab)
  po <- sum(diag(tab)) / n
  pe <- sum(rowSums(tab) * colSums(tab)) / (n^2)
  kap <- (po - pe) / (1 - pe)
  k <- length(lvls)
  pi_k <- (rowSums(tab) + colSums(tab)) / (2 * n)
  pe_ac1 <- if (k > 1) sum(pi_k * (1 - pi_k)) / (k - 1) else 0
  ac1 <- (po - pe_ac1) / (1 - pe_ac1)
  list(n = as.integer(n), po = po, kappa = kap, ac1 = ac1)
}
out$audit_300 <- list(
  harm = calc_kappa_ac1(aud_df$engA_harm, aud_df$engB_harm),
  mech = calc_kappa_ac1(aud_df$engA_mech, aud_df$engB_mech)
)

# ------------------------------------------------------------------
# 5. Tri-National Recall Lag Wilcoxon Signed-Rank Cross-Verification
# ------------------------------------------------------------------
lag_path <- file.path(res_dir, "surgical_trinational_pairs.csv")
out$trinational <- list()
if (file.exists(lag_path)) {
  ldf <- read.csv(lag_path, stringsAsFactors = FALSE)
  run_wilcox <- function(vals) {
    vals <- vals[!is.na(vals)]
    if (length(vals) < 3) return(list(n = length(vals), median = if (length(vals) > 0) median(vals) else NA_real_, p = NA_real_))
    wt <- suppressWarnings(wilcox.test(vals, mu = 0, exact = FALSE))
    list(n = length(vals), median = median(vals), iqr_low = unname(quantile(vals, 0.25)), iqr_high = unname(quantile(vals, 0.75)), p = unname(wt$p.value))
  }
  out$trinational$pooled_vs_post <- run_wilcox(ldf$lag_vs_fda_post_days)
  out$trinational$pooled_vs_init <- run_wilcox(ldf$lag_vs_fda_init_days)
  for (ag in unique(ldf$agency)) {
    sub <- ldf[ldf$agency == ag, ]
    out$trinational[[paste0(ag, "_vs_post")]] <- run_wilcox(sub$lag_vs_fda_post_days)
    out$trinational[[paste0(ag, "_vs_init")]] <- run_wilcox(sub$lag_vs_fda_init_days)
  }
}

out_path <- file.path(res_dir, "r_crossverify.json")
write_json(out, out_path, auto_unbox = TRUE, digits = 10, pretty = TRUE)
cat(sprintf("[R 4.5.3 DONE] Wrote %s & %s\n", out_path, si_path))
