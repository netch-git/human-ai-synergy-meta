#!/usr/bin/env Rscript
# 04_meta_analysis.R — Three-level REML meta-analysis with CR2 cluster-robust SEs
# Separately estimates Synergy (Human+AI vs. max(Human, AI)) and Augmentation
# (Human+AI vs. Human-only), moderator meta-regressions, multilevel Egger test,
# and NACE-assigned sensitivity check.

required_pkgs <- c("metafor", "clubSandwich")
missing_pkgs <- required_pkgs[!vapply(required_pkgs, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing_pkgs) > 0) {
  stop(
    sprintf(
      "Missing required R packages: %s. Install via install.packages(c(%s)).",
      paste(missing_pkgs, collapse = ", "),
      paste(sprintf('"%s"', missing_pkgs), collapse = ", ")
    ),
    call. = FALSE
  )
}

suppressPackageStartupMessages({
  library(metafor)
  library(clubSandwich)
})

args <- commandArgs(trailingOnly = TRUE)
input_path <- if (length(args) >= 1) args[1] else "data/processed/effect_sizes_merged.csv"
out_dir <- if (length(args) >= 2) args[2] else "audited_outputs/tables"
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

if (!file.exists(input_path)) {
  stop(sprintf("Input file not found: %s. Run src/03_compute_effect_sizes.py first.", input_path), call. = FALSE)
}

dat <- read.csv(input_path, stringsAsFactors = FALSE)
if (nrow(dat) < 3) {
  stop("At least 3 coded effect sizes are required to fit the three-level meta-analysis.", call. = FALSE)
}

# Ensure unique study_id and effect_id identifiers
dat$study_id <- as.factor(dat$study_id)
dat$effect_id <- if ("effect_id" %in% names(dat)) as.factor(dat$effect_id) else as.factor(seq_len(nrow(dat)))

compute_level_i2 <- function(fit) {
  W <- diag(1 / fit$vi)
  X <- model.matrix(fit)
  P <- W - W %*% X %*% solve(t(X) %*% W %*% X) %*% t(X) %*% W
  vt <- (fit$k - fit$p) / sum(diag(P))
  total_var <- sum(fit$sigma2) + vt
  list(
    i2_total = 100 * sum(fit$sigma2) / total_var,
    i2_level2 = if (length(fit$sigma2) >= 2) 100 * fit$sigma2[2] / total_var else NA_real_,
    i2_level3 = if (length(fit$sigma2) >= 1) 100 * fit$sigma2[1] / total_var else NA_real_
  )
}

fit_baseline <- function(df, yi_col, vi_col, label) {
  fit <- rma.mv(
    yi = df[[yi_col]],
    V = df[[vi_col]],
    random = ~ 1 | study_id / effect_id,
    data = df,
    method = "REML",
    test = "t"
  )
  cr2 <- coef_test(fit, vcov = "CR2", cluster = df$study_id)
  pred <- predict(fit)
  i2 <- compute_level_i2(fit)
  data.frame(
    baseline = label,
    k_effects = fit$k,
    n_studies = length(unique(df$study_id)),
    estimate_g = round(cr2$beta[1], 4),
    se_cr2 = round(cr2$SE[1], 4),
    t_stat = round(cr2$tstat[1], 3),
    df_satt = round(cr2$df_Satt[1], 2),
    p_value = signif(cr2$p_Satt[1], 4),
    ci_lb = round(pred$ci.lb, 4),
    ci_ub = round(pred$ci.ub, 4),
    pi_lb = round(pred$pi.lb, 4),
    pi_ub = round(pred$pi.ub, 4),
    q_stat = round(fit$QE, 3),
    q_pval = signif(fit$QEp, 4),
    tau2_level3 = round(fit$sigma2[1], 5),
    tau2_level2 = if (length(fit$sigma2) >= 2) round(fit$sigma2[2], 5) else NA_real_,
    i2_total = round(i2$i2_total, 2),
    i2_level2 = round(i2$i2_level2, 2),
    i2_level3 = round(i2$i2_level3, 2),
    stringsAsFactors = FALSE
  )
}

# Table 1: Overall effects (Synergy, Augmentation, and NACE-assigned sensitivity)
table1_rows <- list(
  fit_baseline(dat, "g_synergy", "var_synergy", "Synergy_All"),
  fit_baseline(dat, "g_augmentation", "var_augmentation", "Augmentation_All")
)
dat_nace <- subset(dat, !is.na(nace_code) & nace_code != "UNASSIGNED")
if (nrow(dat_nace) >= 3 && length(unique(dat_nace$study_id)) >= 2) {
  table1_rows[[length(table1_rows) + 1]] <- fit_baseline(
    dat_nace, "g_synergy", "var_synergy", "Synergy_NACE_Assigned_Only"
  )
}
if ("nace_in_eurostat_scope" %in% names(dat)) {
  in_scope_flag <- dat$nace_in_eurostat_scope %in% c(TRUE, "True", "TRUE", 1)
  dat_scope <- dat[in_scope_flag, ]
  if (nrow(dat_scope) >= 3 && length(unique(dat_scope$study_id)) >= 2) {
    table1_rows[[length(table1_rows) + 1]] <- fit_baseline(
      dat_scope, "g_synergy", "var_synergy", "Synergy_Eurostat_InScope_Only"
    )
  }
}
table1 <- do.call(rbind, table1_rows)
write.csv(table1, file.path(out_dir, "table1_overall_effects.csv"), row.names = FALSE)

# Table 2: Moderator meta-regressions on Synergy
candidate_mods <- c("task_type", "model_generation", "expertise", "error_exposure", "time_pressure", "ai_superior")
table2_rows <- list()
for (mod in candidate_mods) {
  if (!(mod %in% names(dat))) next
  sub <- dat[!is.na(dat[[mod]]) & dat[[mod]] != "", ]
  if (nrow(sub) < 4 || length(unique(sub[[mod]])) < 2) next
  form <- as.formula(paste("~", mod))
  fit_m <- tryCatch(
    rma.mv(
      yi = sub$g_synergy,
      V = sub$var_synergy,
      mods = form,
      random = ~ 1 | study_id / effect_id,
      data = sub,
      method = "REML",
      test = "t"
    ),
    error = function(e) NULL
  )
  if (is.null(fit_m)) next
  cr2_m <- tryCatch(coef_test(fit_m, vcov = "CR2", cluster = sub$study_id), error = function(e) NULL)
  if (is.null(cr2_m)) next
  table2_rows[[length(table2_rows) + 1]] <- data.frame(
    moderator = mod,
    term = rownames(cr2_m),
    k_effects = fit_m$k,
    estimate = round(cr2_m$beta, 4),
    se_cr2 = round(cr2_m$SE, 4),
    t_stat = round(cr2_m$tstat, 3),
    p_value = signif(cr2_m$p_Satt, 4),
    qm_stat = round(fit_m$QM, 3),
    qm_pval = signif(fit_m$QMp, 4),
    stringsAsFactors = FALSE
  )
}
table2 <- if (length(table2_rows) > 0) {
  do.call(rbind, table2_rows)
} else {
  data.frame(
    moderator = character(0), term = character(0), k_effects = integer(0),
    estimate = numeric(0), se_cr2 = numeric(0), t_stat = numeric(0),
    p_value = numeric(0), qm_stat = numeric(0), qm_pval = numeric(0)
  )
}
write.csv(table2, file.path(out_dir, "table2_moderator_metareg.csv"), row.names = FALSE)

# Table 3: Multilevel Egger test (publication bias check)
dat$sei_synergy <- sqrt(dat$var_synergy)
dat$sei_augmentation <- sqrt(dat$var_augmentation)
egger_fit <- function(df, yi_col, sei_col, vi_col, label) {
  form <- as.formula(paste("~", sei_col))
  fit_e <- rma.mv(
    yi = df[[yi_col]],
    V = df[[vi_col]],
    mods = form,
    random = ~ 1 | study_id / effect_id,
    data = df,
    method = "REML",
    test = "t"
  )
  cr2_e <- coef_test(fit_e, vcov = "CR2", cluster = df$study_id)
  data.frame(
    baseline = label,
    intercept = round(cr2_e$beta[1], 4),
    slope_sei = round(cr2_e$beta[2], 4),
    slope_se_cr2 = round(cr2_e$SE[2], 4),
    slope_t = round(cr2_e$tstat[2], 3),
    slope_p = signif(cr2_e$p_Satt[2], 4),
    stringsAsFactors = FALSE
  )
}
table3 <- rbind(
  egger_fit(dat, "g_synergy", "sei_synergy", "var_synergy", "Synergy"),
  egger_fit(dat, "g_augmentation", "sei_augmentation", "var_augmentation", "Augmentation")
)
write.csv(table3, file.path(out_dir, "table3_publication_bias.csv"), row.names = FALSE)

message(sprintf("Saved Table 1-3 to %s", out_dir))
