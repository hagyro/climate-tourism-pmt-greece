"""
Measurement model diagnostics for referee response.

Computes: AVE, CR, Fornell-Larcker, HTMT, skewness/kurtosis, SRMR,
VIF, non-response bias, missing data rates, unstandardized + standardized
path coefficients.
"""

import pandas as pd
import numpy as np
import semopy
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor
import os
import sys
import warnings
warnings.filterwarnings("ignore")

BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA_DIR = os.path.join(BASE_DIR, "data", "processed")
TABLE_DIR = os.path.join(BASE_DIR, "output", "tables")
os.makedirs(TABLE_DIR, exist_ok=True)

# Construct definitions
CONSTRUCTS = {
    "SEV": ["sev_temperature", "sev_wildfires", "sev_drought", "sev_floods", "sev_landscape"],
    "VULN": ["vuln_impact", "vuln_sustainability", "vuln_awareness"],
    "SE": ["se_recycling", "se_energy", "se_waste", "se_transport", "se_accommodation"],
    "RE": ["re_individual", "re_opportunities", "re_attract"],
}
ALL_INDICATORS = [item for items in CONSTRUCTS.values() for item in items]

CFA_MODEL = """
SEV =~ sev_temperature + sev_wildfires + sev_drought + sev_floods + sev_landscape
VULN =~ vuln_impact + vuln_sustainability + vuln_awareness
SE =~ se_recycling + se_energy + se_waste + se_transport + se_accommodation
RE =~ re_individual + re_opportunities + re_attract
"""

SEM_MODEL = """
# Measurement model
SEV =~ sev_temperature + sev_wildfires + sev_drought + sev_floods + sev_landscape
VULN =~ vuln_impact + vuln_sustainability + vuln_awareness
SE =~ se_recycling + se_energy + se_waste + se_transport + se_accommodation
RE =~ re_individual + re_opportunities + re_attract

# Structural model
VULN ~ SEV
pm_destination ~ SEV + VULN + SE + RE
SE ~ SEV + VULN
RE ~ SEV + VULN
"""

DEMO_VARS = ["age", "gender", "education", "marital_status", "employment",
             "income", "female", "young", "high_edu"]

# Regression predictors for VIF (matching hierarchical regression in 07_sem_analysis.py)
VIF_PREDICTORS = ["severity_mean", "vulnerability_mean", "se_mean", "re_mean",
                  "female", "young", "high_edu"]


def load_data():
    df = pd.read_csv(os.path.join(DATA_DIR, "survey_pmt_clean.csv"))
    print(f"Loaded {len(df)} observations, {len(df.columns)} variables")
    return df


def safe_float(val, default=np.nan):
    """Safely convert a value to float."""
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def get_standardized_loadings(model, df_cfa):
    """Extract standardized factor loadings from a fitted semopy model.

    Returns dict mapping (construct_name, indicator_name) -> std_loading.
    """
    estimates = model.inspect()
    loadings_df = estimates[estimates["op"] == "~"].copy()

    # Identify which rows are measurement loadings (latent -> indicator)
    # In semopy inspect output, for "SEV =~ x", lval=SEV, rval=x
    construct_set = set(CONSTRUCTS.keys())
    indicator_set = set(ALL_INDICATORS)

    # Try standardized solution first
    std_est = None
    has_std = False
    try:
        std_est = model.inspect(std_est=True)
        has_std = "Est. Std" in std_est.columns
    except Exception:
        pass

    std_loadings = {}
    for _, row in loadings_df.iterrows():
        raw_lval = row["lval"]
        raw_rval = row["rval"]
        # semopy inspect: for "SEV =~ x", lval can be indicator, rval can be construct
        # Detect which is which
        if raw_lval in construct_set and raw_rval in indicator_set:
            lv, ind = raw_lval, raw_rval
        elif raw_rval in construct_set and raw_lval in indicator_set:
            lv, ind = raw_rval, raw_lval
        else:
            continue  # structural path, skip
        if True:
            if has_std and std_est is not None:
                match = std_est[(std_est["lval"] == raw_lval) & (std_est["rval"] == raw_rval) & (std_est["op"] == "~")]
                if len(match) > 0:
                    std_val = safe_float(match["Est. Std"].iloc[0])
                    if not np.isnan(std_val):
                        std_loadings[(lv, ind)] = std_val
                        continue
            # Fallback: manual standardization
            unstd = safe_float(row["Estimate"])
            if not np.isnan(unstd):
                # Get latent and indicator variances from inspect output
                var_section = estimates[(estimates["op"] == "~~") &
                                       (estimates["lval"] == estimates["rval"])]
                # Use original lval/rval names from inspect for variance lookups
                latent_var_row = var_section[var_section["lval"] == lv]
                error_var_row = var_section[var_section["lval"] == raw_lval]
                latent_var = safe_float(latent_var_row["Estimate"].iloc[0]) if len(latent_var_row) > 0 else 1.0
                error_var = safe_float(error_var_row["Estimate"].iloc[0]) if len(error_var_row) > 0 else 0.5
                obs_var = df_cfa[ind].var()
                std_val = unstd * np.sqrt(abs(latent_var)) / np.sqrt(obs_var)
                std_loadings[(lv, ind)] = std_val

    method = "Est. Std" if has_std else "manual"
    return std_loadings, method


def compute_ave_cr(std_loadings):
    """Compute AVE and CR for each construct."""
    results = {}
    for construct, items in CONSTRUCTS.items():
        lambdas = []
        for item in items:
            key = (construct, item)
            if key in std_loadings:
                lambdas.append(std_loadings[key])

        lambdas = np.array(lambdas)
        squared = lambdas ** 2
        error_vars = 1 - squared  # For standardized loadings

        ave = np.mean(squared)
        cr = (np.sum(lambdas)) ** 2 / ((np.sum(lambdas)) ** 2 + np.sum(error_vars))

        results[construct] = {
            "AVE": ave,
            "CR": cr,
            "sqrt_AVE": np.sqrt(ave),
            "n_items": len(lambdas),
            "loadings": dict(zip(items, lambdas)),
        }
    return results


def compute_htmt(df, constructs):
    """Compute HTMT ratio for all construct pairs."""
    construct_names = list(constructs.keys())
    n = len(construct_names)
    htmt_matrix = pd.DataFrame(np.zeros((n, n)),
                                index=construct_names, columns=construct_names)

    for i in range(n):
        for j in range(i + 1, n):
            ci = construct_names[i]
            cj = construct_names[j]
            items_i = constructs[ci]
            items_j = constructs[cj]

            # Heterotrait-heteromethod correlations (between constructs)
            het_corrs = []
            for ii in items_i:
                for jj in items_j:
                    if ii in df.columns and jj in df.columns:
                        r = df[[ii, jj]].dropna().corr().iloc[0, 1]
                        het_corrs.append(abs(r))

            # Monotrait-heteromethod correlations (within each construct)
            mono_i = []
            for a in range(len(items_i)):
                for b in range(a + 1, len(items_i)):
                    if items_i[a] in df.columns and items_i[b] in df.columns:
                        r = df[[items_i[a], items_i[b]]].dropna().corr().iloc[0, 1]
                        mono_i.append(abs(r))

            mono_j = []
            for a in range(len(items_j)):
                for b in range(a + 1, len(items_j)):
                    if items_j[a] in df.columns and items_j[b] in df.columns:
                        r = df[[items_j[a], items_j[b]]].dropna().corr().iloc[0, 1]
                        mono_j.append(abs(r))

            mean_het = np.mean(het_corrs) if het_corrs else 0
            mean_mono_i = np.mean(mono_i) if mono_i else 1
            mean_mono_j = np.mean(mono_j) if mono_j else 1

            denom = np.sqrt(mean_mono_i * mean_mono_j)
            htmt = mean_het / denom if denom > 0 else np.nan

            htmt_matrix.iloc[i, j] = htmt
            htmt_matrix.iloc[j, i] = htmt

    return htmt_matrix


def main():
    out_lines = []

    def printboth(msg=""):
        print(msg)
        out_lines.append(msg)

    df = load_data()
    df_cfa = df[ALL_INDICATORS].dropna()
    printboth(f"CFA sample size (listwise): {len(df_cfa)}")

    # ================================================================
    # FIT CFA MODEL
    # ================================================================
    printboth("\n" + "=" * 70)
    printboth("CFA MODEL FIT")
    printboth("=" * 70)

    cfa_mod = semopy.Model(CFA_MODEL)
    cfa_res = cfa_mod.fit(df_cfa)
    printboth(f"Optimization: {cfa_res}")

    cfa_fit = semopy.calc_stats(cfa_mod)
    for idx in ["chi2", "DoF", "CFI", "TLI", "RMSEA", "GFI", "AGFI", "NFI", "AIC", "BIC"]:
        if idx in cfa_fit.columns:
            val = cfa_fit[idx].iloc[0]
            printboth(f"  {idx:<12}: {val:.4f}" if isinstance(val, float) else f"  {idx:<12}: {val}")
    # chi2/dof ratio
    if "chi2" in cfa_fit.columns and "DoF" in cfa_fit.columns:
        chi2_dof = cfa_fit["chi2"].iloc[0] / cfa_fit["DoF"].iloc[0]
        printboth(f"  {'chi2/dof':<12}: {chi2_dof:.4f}")

    # Get standardized loadings
    std_loadings, method = get_standardized_loadings(cfa_mod, df_cfa)
    printboth(f"\nStandardized loadings method: {method} ({len(std_loadings)} loadings)")

    # ================================================================
    # 1. AVE
    # ================================================================
    printboth("\n" + "=" * 70)
    printboth("1. AVERAGE VARIANCE EXTRACTED (AVE)")
    printboth("=" * 70)

    ave_cr = compute_ave_cr(std_loadings)
    for construct, info in ave_cr.items():
        printboth(f"\n  {construct} (n_items={info['n_items']}):")
        printboth(f"    AVE = {info['AVE']:.4f}")
        printboth(f"    Threshold: AVE > 0.50 => {'PASS' if info['AVE'] > 0.50 else 'BELOW THRESHOLD'}")
        printboth(f"    Individual loadings:")
        for item, lam in info["loadings"].items():
            printboth(f"      {item:<25} lambda={lam:.4f}  lambda^2={lam**2:.4f}")

    # ================================================================
    # 2. COMPOSITE RELIABILITY (CR)
    # ================================================================
    printboth("\n" + "=" * 70)
    printboth("2. COMPOSITE RELIABILITY (CR)")
    printboth("=" * 70)

    for construct, info in ave_cr.items():
        printboth(f"  {construct:<6}: CR = {info['CR']:.4f}  "
                  f"{'PASS' if info['CR'] > 0.70 else 'BELOW 0.70'}")

    # ================================================================
    # 3. FORNELL-LARCKER CRITERION
    # ================================================================
    printboth("\n" + "=" * 70)
    printboth("3. FORNELL-LARCKER CRITERION")
    printboth("=" * 70)

    # Get inter-construct correlations from CFA
    estimates = cfa_mod.inspect()
    cov_rows = estimates[(estimates["op"] == "~~") &
                         (estimates["lval"] != estimates["rval"])]

    construct_names = list(CONSTRUCTS.keys())
    n_c = len(construct_names)
    fl_matrix = pd.DataFrame(np.zeros((n_c, n_c)),
                              index=construct_names, columns=construct_names)

    # Diagonal = sqrt(AVE)
    for i, c in enumerate(construct_names):
        fl_matrix.iloc[i, i] = ave_cr[c]["sqrt_AVE"]

    # Off-diagonal = inter-construct correlations
    # From semopy, covariances need to be converted to correlations
    # Get latent variances
    var_rows = estimates[(estimates["op"] == "~~") &
                         (estimates["lval"] == estimates["rval"])]
    latent_vars = {}
    for _, row in var_rows.iterrows():
        if row["lval"] in construct_names:
            latent_vars[row["lval"]] = float(row["Estimate"])

    for _, row in cov_rows.iterrows():
        lv1 = row["lval"]
        lv2 = row["rval"]
        if lv1 in construct_names and lv2 in construct_names:
            cov = float(row["Estimate"])
            v1 = latent_vars.get(lv1, 1.0)
            v2 = latent_vars.get(lv2, 1.0)
            corr = cov / (np.sqrt(abs(v1)) * np.sqrt(abs(v2)))
            i = construct_names.index(lv1)
            j = construct_names.index(lv2)
            fl_matrix.iloc[i, j] = corr
            fl_matrix.iloc[j, i] = corr

    printboth("\n  Fornell-Larcker Matrix (diagonal = sqrt(AVE), off-diagonal = correlations):")
    printboth(f"  {'':>6}" + "".join(f"{c:>10}" for c in construct_names))
    for i, c in enumerate(construct_names):
        row_str = f"  {c:<6}" + "".join(f"{fl_matrix.iloc[i, j]:>10.4f}" for j in range(n_c))
        printboth(row_str)

    # Check criterion
    printboth("\n  Pairwise checks (sqrt(AVE) should exceed inter-construct correlation):")
    for i in range(n_c):
        for j in range(i + 1, n_c):
            ci = construct_names[i]
            cj = construct_names[j]
            sqrt_ave_i = ave_cr[ci]["sqrt_AVE"]
            sqrt_ave_j = ave_cr[cj]["sqrt_AVE"]
            corr_ij = abs(fl_matrix.iloc[i, j])
            ok_i = sqrt_ave_i > corr_ij
            ok_j = sqrt_ave_j > corr_ij
            status = "PASS" if (ok_i and ok_j) else "FAIL"
            printboth(f"    {ci}-{cj}: |r|={corr_ij:.4f}, sqrt(AVE_{ci})={sqrt_ave_i:.4f}, "
                      f"sqrt(AVE_{cj})={sqrt_ave_j:.4f} => {status}")

    # ================================================================
    # 4. HTMT
    # ================================================================
    printboth("\n" + "=" * 70)
    printboth("4. HTMT (HETEROTRAIT-MONOTRAIT RATIO)")
    printboth("=" * 70)

    htmt_matrix = compute_htmt(df_cfa, CONSTRUCTS)
    printboth(f"\n  {'':>6}" + "".join(f"{c:>10}" for c in construct_names))
    for i, c in enumerate(construct_names):
        row_str = f"  {c:<6}"
        for j in range(n_c):
            if i == j:
                row_str += f"{'---':>10}"
            else:
                val = htmt_matrix.iloc[i, j]
                row_str += f"{val:>10.4f}"
        printboth(row_str)

    printboth("\n  HTMT threshold: < 0.85 (strict) or < 0.90 (liberal)")
    for i in range(n_c):
        for j in range(i + 1, n_c):
            val = htmt_matrix.iloc[i, j]
            ci = construct_names[i]
            cj = construct_names[j]
            status = "PASS (<0.85)" if val < 0.85 else ("MARGINAL (0.85-0.90)" if val < 0.90 else "FAIL (>=0.90)")
            printboth(f"    {ci}-{cj}: HTMT={val:.4f} => {status}")

    # ================================================================
    # 5. SKEWNESS AND KURTOSIS
    # ================================================================
    printboth("\n" + "=" * 70)
    printboth("5. SKEWNESS AND KURTOSIS (16 INDICATOR ITEMS)")
    printboth("=" * 70)

    printboth(f"\n  {'Item':<25} {'N':>5} {'Mean':>7} {'SD':>7} {'Skew':>8} {'Kurt':>8}")
    printboth("  " + "-" * 65)
    for item in ALL_INDICATORS:
        s = df[item].dropna()
        printboth(f"  {item:<25} {len(s):>5} {s.mean():>7.3f} {s.std():>7.3f} "
                  f"{s.skew():>8.3f} {s.kurtosis():>8.3f}")

    printboth("\n  Note: Kurtosis is excess kurtosis (normal = 0).")
    printboth("  Acceptable range: |skewness| < 2, |kurtosis| < 7 (Curran et al., 1996)")

    # ================================================================
    # 6. SRMR
    # ================================================================
    printboth("\n" + "=" * 70)
    printboth("6. SRMR (STANDARDIZED ROOT MEAN SQUARE RESIDUAL)")
    printboth("=" * 70)

    # SRMR not in semopy calc_stats for this version; compute manually
    # Reconstruct model-implied cov from Lambda, Phi, Theta
    srmr_val = np.nan
    try:
        estimates = cfa_mod.inspect()
        construct_names = list(CONSTRUCTS.keys())
        n_items = len(ALL_INDICATORS)
        n_factors = len(construct_names)

        Lambda = np.zeros((n_items, n_factors))
        Theta = np.zeros((n_items, n_items))
        Phi = np.zeros((n_factors, n_factors))

        # Factor loadings
        load_rows = estimates[estimates["op"] == "~"]
        for _, row in load_rows.iterrows():
            ind = row["lval"]
            fac = row["rval"]
            if ind in ALL_INDICATORS and fac in construct_names:
                i = ALL_INDICATORS.index(ind)
                j = construct_names.index(fac)
                Lambda[i, j] = safe_float(row["Estimate"])

        # Factor (co)variances and error variances
        cov_rows = estimates[estimates["op"] == "~~"]
        for _, row in cov_rows.iterrows():
            lv = row["lval"]
            rv = row["rval"]
            val = safe_float(row["Estimate"])
            if lv in construct_names and rv in construct_names:
                i = construct_names.index(lv)
                j = construct_names.index(rv)
                Phi[i, j] = val
                Phi[j, i] = val
            elif lv == rv and lv in ALL_INDICATORS:
                i = ALL_INDICATORS.index(lv)
                Theta[i, i] = val

        # Model-implied: Sigma = Lambda @ Phi @ Lambda.T + Theta
        Sigma = Lambda @ Phi @ Lambda.T + Theta
        S = df_cfa.cov().values
        p = n_items
        d = np.sqrt(np.diag(S))
        std_resid = (S - Sigma) / np.outer(d, d)
        lower = np.tril_indices(p)
        n_el = p * (p + 1) // 2
        srmr_val = np.sqrt(np.sum(std_resid[lower] ** 2) / n_el)
    except Exception as e:
        printboth(f"  SRMR computation error: {e}")
    printboth(f"  SRMR = {srmr_val:.4f}")
    printboth(f"  Threshold: SRMR < 0.08 => {'PASS' if srmr_val < 0.08 else 'ABOVE THRESHOLD'}")

    # ================================================================
    # 7. VIF
    # ================================================================
    printboth("\n" + "=" * 70)
    printboth("7. VARIANCE INFLATION FACTOR (VIF)")
    printboth("=" * 70)

    df_vif = df.copy()
    df_vif["severity_mean"] = df[CONSTRUCTS["SEV"]].mean(axis=1)
    df_vif["vulnerability_mean"] = df[CONSTRUCTS["VULN"]].mean(axis=1)
    df_vif["se_mean"] = df[CONSTRUCTS["SE"]].mean(axis=1)
    df_vif["re_mean"] = df[CONSTRUCTS["RE"]].mean(axis=1)

    # Check which columns exist
    avail_preds = [v for v in VIF_PREDICTORS if v in df_vif.columns]
    df_vif_clean = df_vif[avail_preds].dropna()

    # If high_edu doesn't exist, try high_education
    if "high_edu" not in df_vif.columns and "high_education" in df_vif.columns:
        df_vif["high_edu"] = df_vif["high_education"]
        avail_preds = [v for v in VIF_PREDICTORS if v in df_vif.columns]
        df_vif_clean = df_vif[avail_preds].dropna()

    X_vif = sm.add_constant(df_vif_clean)
    printboth(f"\n  VIF computed on n={len(df_vif_clean)} observations")
    printboth(f"\n  {'Predictor':<25} {'VIF':>8}")
    printboth("  " + "-" * 35)
    for i, col in enumerate(X_vif.columns):
        if col == "const":
            continue
        vif = variance_inflation_factor(X_vif.values, i)
        status = "" if vif < 5 else " (CAUTION >5)" if vif < 10 else " (HIGH >10)"
        printboth(f"  {col:<25} {vif:>8.3f}{status}")

    printboth("\n  Threshold: VIF < 5 acceptable, < 10 tolerable")

    # ================================================================
    # 8. NON-RESPONSE BIAS TEST
    # ================================================================
    printboth("\n" + "=" * 70)
    printboth("8. NON-RESPONSE BIAS TEST (EARLY vs. LATE RESPONDENTS)")
    printboth("=" * 70)

    n_half = len(df) // 2
    early = df.iloc[:n_half]
    late = df.iloc[n_half:]
    printboth(f"\n  Early respondents: n={len(early)}, Late respondents: n={len(late)}")

    test_vars = ["severity_mean", "vulnerability_mean", "se_mean", "re_mean",
                 "pm_destination", "pm_wtp"]

    # Create composites for the full df
    df_bias = df.copy()
    df_bias["severity_mean"] = df[CONSTRUCTS["SEV"]].mean(axis=1)
    df_bias["vulnerability_mean"] = df[CONSTRUCTS["VULN"]].mean(axis=1)
    df_bias["se_mean"] = df[CONSTRUCTS["SE"]].mean(axis=1)
    df_bias["re_mean"] = df[CONSTRUCTS["RE"]].mean(axis=1)

    early_b = df_bias.iloc[:n_half]
    late_b = df_bias.iloc[n_half:]

    printboth(f"\n  {'Variable':<25} {'Early M':>8} {'Late M':>8} {'t':>8} {'p':>8} {'Sig':>5}")
    printboth("  " + "-" * 65)
    for var in test_vars:
        if var not in df_bias.columns:
            continue
        e = early_b[var].dropna()
        l = late_b[var].dropna()
        t_stat, p_val = stats.ttest_ind(e, l, equal_var=False)
        sig = "***" if p_val < 0.001 else "**" if p_val < 0.01 else "*" if p_val < 0.05 else ""
        printboth(f"  {var:<25} {e.mean():>8.3f} {l.mean():>8.3f} {t_stat:>8.3f} {p_val:>8.4f} {sig:>5}")

    printboth("\n  Interpretation: Non-significant p-values suggest no non-response bias.")

    # ================================================================
    # 9. MISSING DATA RATES
    # ================================================================
    printboth("\n" + "=" * 70)
    printboth("9. MISSING DATA RATES")
    printboth("=" * 70)

    all_check_vars = ALL_INDICATORS + [v for v in DEMO_VARS if v in df.columns]
    printboth(f"\n  {'Variable':<30} {'N':>5} {'Missing':>8} {'% Missing':>10}")
    printboth("  " + "-" * 55)
    for var in all_check_vars:
        if var not in df.columns:
            continue
        n_total = len(df)
        n_missing = df[var].isna().sum()
        pct = 100 * n_missing / n_total
        printboth(f"  {var:<30} {n_total:>5} {n_missing:>8} {pct:>9.2f}%")

    # ================================================================
    # 10. UNSTANDARDIZED AND STANDARDIZED SEM PATH COEFFICIENTS
    # ================================================================
    printboth("\n" + "=" * 70)
    printboth("10. SEM STRUCTURAL PATH COEFFICIENTS (UNSTANDARDIZED + STANDARDIZED)")
    printboth("=" * 70)

    sem_vars = ALL_INDICATORS + ["pm_destination"]
    df_sem = df[sem_vars].dropna()
    printboth(f"\n  SEM sample: {len(df_sem)} (listwise deletion)")

    sem_mod = semopy.Model(SEM_MODEL)
    sem_res = sem_mod.fit(df_sem)
    printboth(f"  Optimization: {sem_res}")

    sem_fit = semopy.calc_stats(sem_mod)
    for idx in ["chi2", "DoF", "CFI", "TLI", "RMSEA", "GFI"]:
        if idx in sem_fit.columns:
            val = sem_fit[idx].iloc[0]
            printboth(f"  {idx:<12}: {val:.4f}" if isinstance(val, float) else f"  {idx:<12}: {val}")
    if "chi2" in sem_fit.columns and "DoF" in sem_fit.columns:
        chi2_dof = sem_fit["chi2"].iloc[0] / sem_fit["DoF"].iloc[0]
        printboth(f"  {'chi2/dof':<12}: {chi2_dof:.4f}")

    sem_estimates = sem_mod.inspect()

    # Try to get standardized estimates
    try:
        sem_std = sem_mod.inspect(std_est=True)
        has_std = "Est. Std" in sem_std.columns
    except Exception:
        sem_std = sem_estimates.copy()
        has_std = False

    # Structural paths only
    structural_dvs = ["pm_destination", "VULN", "SE", "RE"]
    struct_paths = sem_estimates[
        (sem_estimates["op"] == "~") &
        (sem_estimates["lval"].isin(structural_dvs))
    ].copy()

    if has_std:
        struct_std = sem_std[
            (sem_std["op"] == "~") &
            (sem_std["lval"].isin(structural_dvs))
        ].copy()

    printboth(f"\n  {'DV':<18} {'IV':<10} {'B (unstd)':>10} {'SE':>8} {'z':>8} {'p':>8} "
              + (f"{'Beta (std)':>12}" if has_std else ""))
    printboth("  " + "-" * (75 + (12 if has_std else 0)))

    for _, row in struct_paths.iterrows():
        dv = row["lval"]
        iv = row["rval"]
        est = safe_float(row["Estimate"])
        se_val = safe_float(row.get("Std. Err"))
        z_val = safe_float(row.get("z-value"))
        p_val = safe_float(row.get("p-value"))

        sig = ""
        if pd.notna(p_val):
            sig = "***" if p_val < 0.001 else "**" if p_val < 0.01 else "*" if p_val < 0.05 else ""

        se_s = f"{se_val:>8.3f}" if pd.notna(se_val) else f"{'---':>8}"
        z_s = f"{z_val:>8.3f}" if pd.notna(z_val) else f"{'---':>8}"
        p_s = f"{p_val:>8.4f}" if pd.notna(p_val) else f"{'---':>8}"

        std_str = ""
        if has_std:
            match = struct_std[(struct_std["lval"] == dv) & (struct_std["rval"] == iv)]
            if len(match) > 0:
                std_val = safe_float(match["Est. Std"].iloc[0])
                std_str = f"{std_val:>12.4f}" if pd.notna(std_val) else f"{'---':>12}"
            else:
                std_str = f"{'---':>12}"

        printboth(f"  {dv:<18} {iv:<10} {est:>10.4f} {se_s} {z_s} {p_s} {sig:>3} {std_str}")

    # Measurement loadings (unstd + std)
    printboth(f"\n  Measurement Loadings (Unstandardized + Standardized):")
    meas_paths = sem_estimates[
        (sem_estimates["op"] == "~") &
        (~sem_estimates["lval"].isin(structural_dvs))
    ].copy()

    if has_std:
        meas_std = sem_std[
            (sem_std["op"] == "~") &
            (~sem_std["lval"].isin(structural_dvs))
        ].copy()

    printboth(f"\n  {'Construct':<8} {'Indicator':<25} {'B (unstd)':>10} {'SE':>8} {'z':>8} {'p':>8} "
              + (f"{'Beta (std)':>12}" if has_std else ""))
    printboth("  " + "-" * (72 + (12 if has_std else 0)))

    for _, row in meas_paths.iterrows():
        lv = row["lval"]
        ind = row["rval"]
        est = safe_float(row["Estimate"])
        se_val = safe_float(row.get("Std. Err"))
        z_val = safe_float(row.get("z-value"))
        p_val = safe_float(row.get("p-value"))

        sig = ""
        if pd.notna(p_val):
            sig = "***" if p_val < 0.001 else "**" if p_val < 0.01 else "*" if p_val < 0.05 else ""

        se_s = f"{se_val:>8.3f}" if pd.notna(se_val) else f"{'---':>8}"
        z_s = f"{z_val:>8.3f}" if pd.notna(z_val) else f"{'---':>8}"
        p_s = f"{p_val:>8.4f}" if pd.notna(p_val) else f"{'---':>8}"

        std_str = ""
        if has_std:
            match = meas_std[(meas_std["lval"] == lv) & (meas_std["rval"] == ind)]
            if len(match) > 0:
                std_val = safe_float(match["Est. Std"].iloc[0])
                std_str = f"{std_val:>12.4f}" if pd.notna(std_val) else f"{'---':>12}"
            else:
                std_str = f"{'---':>12}"

        printboth(f"  {lv:<8} {ind:<25} {est:>10.4f} {se_s} {z_s} {p_s} {sig:>3} {std_str}")

    # ================================================================
    # SAVE OUTPUT
    # ================================================================
    output_path = os.path.join(TABLE_DIR, "measurement_diagnostics.txt")
    with open(output_path, "w") as f:
        f.write("\n".join(out_lines))
    printboth(f"\n\nResults saved to: {output_path}")
    printboth("=" * 70)
    printboth("ALL MEASUREMENT DIAGNOSTICS COMPLETE")
    printboth("=" * 70)


if __name__ == "__main__":
    main()
