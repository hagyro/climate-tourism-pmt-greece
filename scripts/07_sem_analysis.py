"""
Structural Equation Modeling (SEM) analysis using Protection Motivation Theory.

Model specification:
- Perceived Severity (latent) -> Protection Motivation
- Perceived Vulnerability (latent) -> Protection Motivation
- Self-Efficacy (latent) -> Protection Motivation
- Response Efficacy (latent) -> Protection Motivation
- Coping Appraisal mediates Threat Appraisal -> PM

Uses semopy (Python SEM library with lavaan-like syntax).
"""

import pandas as pd
import numpy as np
import semopy
from scipy import stats
import os
import warnings
warnings.filterwarnings("ignore")

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "processed")
TABLE_DIR = os.path.join(os.path.dirname(__file__), "..", "output", "tables")
os.makedirs(TABLE_DIR, exist_ok=True)


def load_data():
    df = pd.read_csv(os.path.join(DATA_DIR, "survey_pmt_clean.csv"))
    print(f"Loaded {len(df)} observations, {len(df.columns)} variables")
    return df


# === STEP 1: Confirmatory Factor Analysis ===

def run_cfa(df):
    """
    CFA: Confirm the measurement model for PMT constructs.
    Using the items with best theoretical fit and reliability.
    """
    print("\n" + "=" * 60)
    print("STEP 1: CONFIRMATORY FACTOR ANALYSIS")
    print("=" * 60)

    # CFA model specification
    # We use a parsimonious set of indicators per construct
    cfa_model = """
    # Perceived Severity (climate threats)
    SEV =~ sev_temperature + sev_wildfires + sev_drought + sev_floods + sev_landscape

    # Perceived Vulnerability (climate impact on tourism)
    VULN =~ vuln_impact + vuln_sustainability + vuln_awareness

    # Self-Efficacy (sustainable behaviors)
    SE =~ se_recycling + se_energy + se_waste + se_transport + se_accommodation

    # Response Efficacy
    RE =~ re_individual + re_opportunities + re_attract
    """

    # Drop rows with missing values on model variables
    model_vars = [
        "sev_temperature", "sev_wildfires", "sev_drought", "sev_floods", "sev_landscape",
        "vuln_impact", "vuln_sustainability", "vuln_awareness",
        "se_recycling", "se_energy", "se_waste", "se_transport", "se_accommodation",
        "re_individual", "re_opportunities", "re_attract",
    ]
    df_cfa = df[model_vars].dropna()
    print(f"\n  CFA sample: {len(df_cfa)} (after listwise deletion)")

    # Fit CFA
    mod = semopy.Model(cfa_model)
    res = mod.fit(df_cfa)
    print(f"\n  Optimization result: {res}")

    # Get fit indices
    fit = semopy.calc_stats(mod)
    print("\n  Model Fit Indices:")
    print("  " + "-" * 40)
    for idx_name in ["chi2", "dof", "chi2/dof", "CFI", "TLI", "RMSEA", "SRMR", "AIC", "BIC"]:
        if idx_name in fit.columns:
            val = fit[idx_name].iloc[0]
            print(f"  {idx_name:<12}: {val:.4f}" if isinstance(val, float) else f"  {idx_name:<12}: {val}")

    # Factor loadings
    estimates = mod.inspect()
    loadings = estimates[estimates["op"] == "~"]
    print("\n  Factor Loadings:")
    print("  " + "-" * 60)
    print(f"  {'Latent':<8} {'Indicator':<25} {'Estimate':>10} {'Std.Err':>10} {'z-value':>10}")
    print("  " + "-" * 60)
    for _, row in loadings.iterrows():
        lv = row["lval"]
        ind = row["rval"]
        def safe_float(val):
            try:
                return float(val)
            except (ValueError, TypeError):
                return np.nan
        est = safe_float(row["Estimate"])
        se = safe_float(row.get("Std. Err", np.nan))
        z = safe_float(row.get("z-value", np.nan))
        se_str = f"{se:>10.3f}" if pd.notna(se) else f"{'---':>10}"
        z_str = f"{z:>10.3f}" if pd.notna(z) else f"{'---':>10}"
        est_str = f"{est:>10.3f}" if pd.notna(est) else f"{'---':>10}"
        print(f"  {lv:<8} {ind:<25} {est_str} {se_str} {z_str}")

    # Save loadings
    loadings_out = loadings[["lval", "rval", "Estimate", "Std. Err", "z-value", "p-value"]].copy()
    loadings_out.columns = ["Latent", "Indicator", "Loading", "SE", "z", "p"]
    loadings_out.to_csv(os.path.join(TABLE_DIR, "cfa_loadings.csv"), index=False)

    # Latent correlations
    corrs = estimates[estimates["op"] == "~~"]
    latent_corrs = corrs[corrs["lval"] != corrs["rval"]]
    if len(latent_corrs) > 0:
        print("\n  Latent Factor Correlations:")
        for _, row in latent_corrs.iterrows():
            print(f"  {row['lval']} <-> {row['rval']}: {row['Estimate']:.3f}")

    return mod, fit


# === STEP 2: Full Structural Model ===

def run_sem(df):
    """
    Full PMT structural model.

    Threat Appraisal (Severity + Vulnerability) -> Protection Motivation
    Coping Appraisal (Self-Efficacy + Response Efficacy) -> Protection Motivation
    Vulnerability mediates Severity -> PM
    """
    print("\n" + "=" * 60)
    print("STEP 2: STRUCTURAL EQUATION MODEL (PMT)")
    print("=" * 60)

    sem_model = """
    # === Measurement Model ===
    # Perceived Severity
    SEV =~ sev_temperature + sev_wildfires + sev_drought + sev_floods + sev_landscape

    # Perceived Vulnerability
    VULN =~ vuln_impact + vuln_sustainability + vuln_awareness

    # Self-Efficacy
    SE =~ se_recycling + se_energy + se_waste + se_transport + se_accommodation

    # Response Efficacy
    RE =~ re_individual + re_opportunities + re_attract

    # === Structural Model ===
    # Threat appraisal paths
    VULN ~ SEV
    pm_destination ~ SEV + VULN + SE + RE

    # Coping appraisal
    SE ~ SEV + VULN
    RE ~ SEV + VULN
    """

    model_vars = [
        "sev_temperature", "sev_wildfires", "sev_drought", "sev_floods", "sev_landscape",
        "vuln_impact", "vuln_sustainability", "vuln_awareness",
        "se_recycling", "se_energy", "se_waste", "se_transport", "se_accommodation",
        "re_individual", "re_opportunities", "re_attract",
        "pm_destination",
    ]
    df_sem = df[model_vars].dropna()
    print(f"\n  SEM sample: {len(df_sem)} (after listwise deletion)")

    mod = semopy.Model(sem_model)
    res = mod.fit(df_sem)
    print(f"  Optimization: {res}")

    # Fit indices
    fit = semopy.calc_stats(mod)
    print("\n  Model Fit:")
    for idx_name in ["chi2", "dof", "chi2/dof", "CFI", "TLI", "RMSEA", "SRMR"]:
        if idx_name in fit.columns:
            val = fit[idx_name].iloc[0]
            print(f"  {idx_name:<12}: {val:.4f}" if isinstance(val, float) else f"  {idx_name:<12}: {val}")

    # Structural paths
    estimates = mod.inspect()

    # Separate measurement and structural paths
    structural = estimates[
        (estimates["op"] == "~") &
        (estimates["lval"].isin(["pm_destination", "VULN", "SE", "RE"]))
    ]

    print("\n  Structural Paths (PMT Model):")
    print("  " + "-" * 70)
    print(f"  {'DV':<18} {'IV':<10} {'Estimate':>10} {'Std.Err':>10} {'z-value':>10} {'p-value':>10}")
    print("  " + "-" * 70)
    for _, row in structural.iterrows():
        def sf(val):
            try:
                return float(val)
            except (ValueError, TypeError):
                return np.nan
        pval = sf(row.get("p-value", np.nan))
        pval = pval if pd.notna(pval) else 1.0
        sig = "***" if pval < 0.001 else "**" if pval < 0.01 else "*" if pval < 0.05 else ""
        est = sf(row["Estimate"])
        se = sf(row.get("Std. Err", np.nan))
        z = sf(row.get("z-value", np.nan))
        est_s = f"{est:>10.3f}" if pd.notna(est) else f"{'---':>10}"
        se_s = f"{se:>10.3f}" if pd.notna(se) else f"{'---':>10}"
        z_s = f"{z:>10.3f}" if pd.notna(z) else f"{'---':>10}"
        p_s = f"{pval:>10.4f}" if pval < 1.0 else f"{'---':>10}"
        print(f"  {row['lval']:<18} {row['rval']:<10} {est_s} {se_s} {z_s} {p_s} {sig}")

    # Save all estimates
    estimates.to_csv(os.path.join(TABLE_DIR, "sem_estimates.csv"), index=False)

    # R-squared for endogenous variables
    print("\n  Variance Explained (R²):")
    # Calculate R² from the model
    try:
        r2 = mod.inspect(mode="r2")
        if r2 is not None:
            print(r2)
    except:
        pass

    return mod, fit, estimates


# === STEP 3: Hierarchical Multiple Regression (robustness) ===

def run_hierarchical_regression(df):
    """
    Hierarchical multiple regression as robustness check.
    Block 1: Demographics
    Block 2: Severity
    Block 3: Vulnerability
    Block 4: Coping (SE + RE)
    """
    print("\n" + "=" * 60)
    print("STEP 3: HIERARCHICAL MULTIPLE REGRESSION (ROBUSTNESS)")
    print("=" * 60)

    from sklearn.linear_model import LinearRegression

    # Create composite scores
    df_reg = df.copy()
    df_reg["severity_comp"] = df[[c for c in df.columns if c.startswith("sev_") and c != "sev_sealevel"]].mean(axis=1)
    df_reg["vulnerability_comp"] = df[["vuln_awareness", "vuln_impact", "vuln_sustainability"]].mean(axis=1)
    df_reg["self_efficacy_comp"] = df[[c for c in df.columns if c.startswith("se_")]].mean(axis=1)
    df_reg["response_efficacy_comp"] = df[[c for c in df.columns if c.startswith("re_")]].mean(axis=1)

    dv = "pm_destination"
    blocks = [
        ("Demographics", ["female", "young", "high_edu"]),
        ("+ Severity", ["female", "young", "high_edu", "severity_comp"]),
        ("+ Vulnerability", ["female", "young", "high_edu", "severity_comp", "vulnerability_comp"]),
        ("+ Coping", ["female", "young", "high_edu", "severity_comp", "vulnerability_comp",
                      "self_efficacy_comp", "response_efficacy_comp"]),
    ]

    import statsmodels.api as sm

    print(f"\n  DV: {dv} (Climate Crisis Influence on Destination Choice)")
    print("  " + "=" * 70)

    results_rows = []
    for block_name, ivs in blocks:
        df_block = df_reg[[dv] + ivs].dropna()
        X = sm.add_constant(df_block[ivs])
        y = df_block[dv]
        model = sm.OLS(y, X).fit()

        print(f"\n  {block_name}:")
        print(f"    N={len(df_block)}, R²={model.rsquared:.4f}, Adj.R²={model.rsquared_adj:.4f}, F={model.fvalue:.2f}, p={model.f_pvalue:.2e}")
        for var in ivs:
            coef = model.params[var]
            pval = model.pvalues[var]
            se = model.bse[var]
            sig = "***" if pval < 0.001 else "**" if pval < 0.01 else "*" if pval < 0.05 else ""
            print(f"    {var:<30} B={coef:>7.3f}  SE={se:.3f}  p={pval:.4f} {sig}")

        results_rows.append({
            "block": block_name, "n": len(df_block),
            "r2": round(model.rsquared, 4), "adj_r2": round(model.rsquared_adj, 4),
            "f": round(model.fvalue, 2), "f_p": model.f_pvalue,
        })

    results_df = pd.DataFrame(results_rows)
    results_df.to_csv(os.path.join(TABLE_DIR, "hierarchical_regression.csv"), index=False)
    print(f"\n  Delta R² from demographics to full model: {results_rows[-1]['r2'] - results_rows[0]['r2']:.4f}")

    return results_df


# === STEP 4: Ordered Logit for WTP ===

def run_wtp_ordered_logit(df):
    """
    Ordered logistic regression for Willingness to Pay.
    """
    print("\n" + "=" * 60)
    print("STEP 4: ORDERED LOGIT — WTP FOR ECO-FRIENDLY OPTIONS")
    print("=" * 60)

    from statsmodels.miscmodels.ordinal_model import OrderedModel

    df_wtp = df.copy()
    df_wtp["severity_comp"] = df[[c for c in df.columns if c.startswith("sev_") and c != "sev_sealevel"]].mean(axis=1)
    df_wtp["vulnerability_comp"] = df[["vuln_awareness", "vuln_impact", "vuln_sustainability"]].mean(axis=1)
    df_wtp["self_efficacy_comp"] = df[[c for c in df.columns if c.startswith("se_")]].mean(axis=1)
    df_wtp["response_efficacy_comp"] = df[[c for c in df.columns if c.startswith("re_")]].mean(axis=1)

    ivs = ["severity_comp", "vulnerability_comp", "self_efficacy_comp",
           "response_efficacy_comp", "female", "young", "high_edu"]
    dv = "pm_wtp"

    df_wtp = df_wtp[[dv] + ivs].dropna()
    print(f"\n  Sample: {len(df_wtp)} (after dropping missing)")
    print(f"  WTP distribution:")
    print(df_wtp[dv].value_counts().sort_index().to_string())

    try:
        mod = OrderedModel(df_wtp[dv], df_wtp[ivs], distr="logit")
        res = mod.fit(method="bfgs", disp=False)
        print(f"\n  Pseudo R²: {res.prsquared:.4f}")
        print(f"  Log-Likelihood: {res.llf:.2f}")
        print(f"\n  Coefficients:")
        print("  " + "-" * 65)
        for var in ivs:
            coef = res.params[var]
            se = res.bse[var]
            pval = res.pvalues[var]
            sig = "***" if pval < 0.001 else "**" if pval < 0.01 else "*" if pval < 0.05 else ""
            or_val = np.exp(coef)
            print(f"  {var:<30} B={coef:>7.3f}  SE={se:.3f}  OR={or_val:.3f}  p={pval:.4f} {sig}")

        # Save results
        summary_df = pd.DataFrame({
            "variable": ivs,
            "coef": [res.params[v] for v in ivs],
            "se": [res.bse[v] for v in ivs],
            "odds_ratio": [np.exp(res.params[v]) for v in ivs],
            "p_value": [res.pvalues[v] for v in ivs],
        })
        summary_df.to_csv(os.path.join(TABLE_DIR, "ordered_logit_wtp.csv"), index=False)
        return res
    except Exception as e:
        print(f"  Error: {e}")
        return None


# === STEP 5: Multi-Group Comparison ===

def run_multigroup_analysis(df):
    """
    Compare PMT model across demographic groups using composite scores.
    Since semopy multi-group SEM is limited, we use regression-based comparison.
    """
    print("\n" + "=" * 60)
    print("STEP 5: MULTI-GROUP ANALYSIS (DEMOGRAPHIC MODERATION)")
    print("=" * 60)

    import statsmodels.api as sm

    df_mg = df.copy()
    df_mg["severity_comp"] = df[[c for c in df.columns if c.startswith("sev_") and c != "sev_sealevel"]].mean(axis=1)
    df_mg["vulnerability_comp"] = df[["vuln_awareness", "vuln_impact", "vuln_sustainability"]].mean(axis=1)
    df_mg["self_efficacy_comp"] = df[[c for c in df.columns if c.startswith("se_")]].mean(axis=1)
    df_mg["response_efficacy_comp"] = df[[c for c in df.columns if c.startswith("re_")]].mean(axis=1)

    dv = "pm_destination"
    ivs = ["severity_comp", "vulnerability_comp", "self_efficacy_comp", "response_efficacy_comp"]

    # Moderation by gender
    print("\n  --- Gender Moderation ---")
    for gender_val, label in [(0, "Male"), (1, "Female")]:
        sub = df_mg[df_mg["female"] == gender_val][[dv] + ivs].dropna()
        X = sm.add_constant(sub[ivs])
        y = sub[dv]
        mod = sm.OLS(y, X).fit()
        print(f"\n  {label} (n={len(sub)}): R²={mod.rsquared:.4f}")
        for var in ivs:
            sig = "***" if mod.pvalues[var] < 0.001 else "**" if mod.pvalues[var] < 0.01 else "*" if mod.pvalues[var] < 0.05 else ""
            print(f"    {var:<30} B={mod.params[var]:>7.3f}  p={mod.pvalues[var]:.4f} {sig}")

    # Moderation by age
    print("\n  --- Age Moderation ---")
    for age_val, label in [(1, "Young (18-34)"), (0, "Older (35+)")]:
        sub = df_mg[df_mg["young"] == age_val][[dv] + ivs].dropna()
        X = sm.add_constant(sub[ivs])
        y = sub[dv]
        mod = sm.OLS(y, X).fit()
        print(f"\n  {label} (n={len(sub)}): R²={mod.rsquared:.4f}")
        for var in ivs:
            sig = "***" if mod.pvalues[var] < 0.001 else "**" if mod.pvalues[var] < 0.01 else "*" if mod.pvalues[var] < 0.05 else ""
            print(f"    {var:<30} B={mod.params[var]:>7.3f}  p={mod.pvalues[var]:.4f} {sig}")

    # Interaction model (formal moderation test)
    print("\n  --- Formal Interaction Tests ---")
    df_int = df_mg[[dv] + ivs + ["female", "young"]].dropna()
    df_int["vuln_x_female"] = df_int["vulnerability_comp"] * df_int["female"]
    df_int["vuln_x_young"] = df_int["vulnerability_comp"] * df_int["young"]
    df_int["sev_x_female"] = df_int["severity_comp"] * df_int["female"]
    df_int["sev_x_young"] = df_int["severity_comp"] * df_int["young"]

    int_ivs = ivs + ["female", "young", "vuln_x_female", "vuln_x_young", "sev_x_female", "sev_x_young"]
    X = sm.add_constant(df_int[int_ivs])
    y = df_int[dv]
    mod = sm.OLS(y, X).fit()
    print(f"\n  Full interaction model: R²={mod.rsquared:.4f}, Adj.R²={mod.rsquared_adj:.4f}")
    print(f"  Interaction terms:")
    for var in ["vuln_x_female", "vuln_x_young", "sev_x_female", "sev_x_young"]:
        sig = "***" if mod.pvalues[var] < 0.001 else "**" if mod.pvalues[var] < 0.01 else "*" if mod.pvalues[var] < 0.05 else ""
        print(f"    {var:<30} B={mod.params[var]:>7.3f}  p={mod.pvalues[var]:.4f} {sig}")


if __name__ == "__main__":
    print("=" * 60)
    print("SEM ANALYSIS — PROTECTION MOTIVATION THEORY")
    print("=" * 60)

    df = load_data()

    # Step 1: CFA
    cfa_mod, cfa_fit = run_cfa(df)

    # Step 2: Full SEM
    sem_mod, sem_fit, sem_est = run_sem(df)

    # Step 3: Hierarchical regression (robustness)
    hier_results = run_hierarchical_regression(df)

    # Step 4: Ordered logit for WTP
    wtp_results = run_wtp_ordered_logit(df)

    # Step 5: Multi-group analysis
    run_multigroup_analysis(df)

    print("\n" + "=" * 60)
    print("ALL ANALYSES COMPLETE")
    print("=" * 60)
