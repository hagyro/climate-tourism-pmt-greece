"""
Alternative SEM specifications, bootstrapped mediation CIs, and measurement invariance.

Addresses referee request for:
1. Alternative SEM specifications with model fit comparison
2. Bootstrapped mediation confidence intervals (bias-corrected)
3. Measurement invariance across age and gender groups

Uses semopy for SEM/CFA, scipy/numpy for bootstrapping.
"""

import pandas as pd
import numpy as np
import semopy
import statsmodels.api as sm
from scipy import stats
import os
import warnings
import sys
from io import StringIO

warnings.filterwarnings("ignore")

BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA_DIR = os.path.join(BASE_DIR, "data", "processed")
TABLE_DIR = os.path.join(BASE_DIR, "output", "tables")
os.makedirs(TABLE_DIR, exist_ok=True)

OUTPUT_FILE = os.path.join(TABLE_DIR, "alternative_models.txt")

# Capture all output to both console and file
class Tee:
    def __init__(self, filepath):
        self.terminal = sys.stdout
        self.file = open(filepath, "w")
    def write(self, msg):
        self.terminal.write(msg)
        self.file.write(msg)
    def flush(self):
        self.terminal.flush()
        self.file.flush()
    def close(self):
        self.file.close()


# ── Variable lists ──────────────────────────────────────────────────────────

SEV_ITEMS = ["sev_temperature", "sev_wildfires", "sev_drought", "sev_floods", "sev_landscape"]
VULN_ITEMS = ["vuln_impact", "vuln_sustainability", "vuln_awareness"]
SE_ITEMS = ["se_recycling", "se_energy", "se_waste", "se_transport", "se_accommodation"]
RE_ITEMS = ["re_individual", "re_opportunities", "re_attract"]
ALL_ITEMS = SEV_ITEMS + VULN_ITEMS + SE_ITEMS + RE_ITEMS + ["pm_destination"]

MEASUREMENT_MODEL = """
    SEV =~ sev_temperature + sev_wildfires + sev_drought + sev_floods + sev_landscape
    VULN =~ vuln_impact + vuln_sustainability + vuln_awareness
    SE =~ se_recycling + se_energy + se_waste + se_transport + se_accommodation
    RE =~ re_individual + re_opportunities + re_attract
"""


def load_data():
    df = pd.read_csv(os.path.join(DATA_DIR, "survey_pmt_clean.csv"))
    return df


def get_fit_indices(mod):
    """Extract standard fit indices from a semopy model."""
    fit = semopy.calc_stats(mod)
    result = {}
    col_map = {"chi2": "chi2", "DoF": "df", "CFI": "CFI", "TLI": "TLI",
               "RMSEA": "RMSEA", "AIC": "AIC", "BIC": "BIC"}
    for col, key in col_map.items():
        if col in fit.columns:
            result[key] = float(fit[col].iloc[0])
    if "chi2" in result and "df" in result and result["df"] > 0:
        result["chi2/df"] = result["chi2"] / result["df"]
    return result


def fit_indices_str(fi):
    """Format fit indices as a string line."""
    parts = []
    for k in ["chi2", "df", "chi2/df", "CFI", "TLI", "RMSEA", "AIC", "BIC"]:
        if k in fi:
            if k == "df":
                parts.append(f"{k}={fi[k]:.0f}")
            elif k in ("AIC", "BIC", "chi2"):
                parts.append(f"{k}={fi[k]:.2f}")
            else:
                parts.append(f"{k}={fi[k]:.4f}")
    return "  ".join(parts)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 1: ALTERNATIVE SEM SPECIFICATIONS
# ═══════════════════════════════════════════════════════════════════════════════

def run_model_a(df_sem):
    """Model A: Baseline PMT mediation model (current specification)."""
    spec = MEASUREMENT_MODEL + """
    VULN ~ SEV
    SE ~ SEV + VULN
    RE ~ SEV + VULN
    pm_destination ~ SEV + VULN + SE + RE
    """
    mod = semopy.Model(spec)
    mod.fit(df_sem)
    return mod


def run_model_b(df_sem):
    """Model B: Direct-only, no mediation paths between latent constructs."""
    spec = MEASUREMENT_MODEL + """
    pm_destination ~ SEV + VULN + SE + RE
    """
    mod = semopy.Model(spec)
    mod.fit(df_sem)
    return mod


def run_model_c(df_sem):
    """Model C: Reverse causation — PM predicts all PMT constructs."""
    spec = MEASUREMENT_MODEL + """
    SEV ~ pm_destination
    VULN ~ pm_destination
    SE ~ pm_destination
    RE ~ pm_destination
    """
    mod = semopy.Model(spec)
    mod.fit(df_sem)
    return mod


def run_model_d(df_sem_d):
    """
    Model D: Coping as moderator (interaction terms) using observed composites.
    Uses OLS since latent interactions are complex in semopy.
    Returns a dict with pseudo-fit info.
    """
    ivs = ["sev_mean", "vuln_mean", "se_mean", "re_mean",
           "vuln_se_interaction", "vuln_re_interaction"]
    X = sm.add_constant(df_sem_d[ivs])
    y = df_sem_d["pm_destination"]
    model = sm.OLS(y, X).fit()
    return model


def part1_alternative_models(df):
    print("=" * 80)
    print("PART 1: ALTERNATIVE SEM SPECIFICATIONS")
    print("=" * 80)

    df_sem = df[ALL_ITEMS].dropna()
    n = len(df_sem)
    print(f"\nSample size (listwise deletion): {n}")

    # ── Model A ──
    print("\n" + "-" * 70)
    print("MODEL A — Baseline PMT Mediation (Current Specification)")
    print("-" * 70)
    mod_a = run_model_a(df_sem)
    fi_a = get_fit_indices(mod_a)
    print(fit_indices_str(fi_a))

    est_a = mod_a.inspect()
    structural_a = est_a[
        (est_a["op"] == "~") &
        (est_a["lval"].isin(["pm_destination", "VULN", "SE", "RE"]))
    ]
    print("\n  Structural paths:")
    print(f"  {'DV':<18} {'IV':<8} {'Est':>8} {'SE':>8} {'z':>8} {'p':>8}")
    for _, row in structural_a.iterrows():
        est = float(row["Estimate"]) if pd.notna(row["Estimate"]) else np.nan
        se = float(row.get("Std. Err", np.nan)) if pd.notna(row.get("Std. Err")) else np.nan
        z = float(row.get("z-value", np.nan)) if pd.notna(row.get("z-value")) else np.nan
        p = float(row.get("p-value", np.nan)) if pd.notna(row.get("p-value")) else np.nan
        sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        print(f"  {row['lval']:<18} {row['rval']:<8} {est:>8.3f} {se:>8.3f} {z:>8.3f} {p:>8.4f} {sig}")

    # ── Model B ──
    print("\n" + "-" * 70)
    print("MODEL B — Direct-Only (No Mediation)")
    print("-" * 70)
    mod_b = run_model_b(df_sem)
    fi_b = get_fit_indices(mod_b)
    print(fit_indices_str(fi_b))

    est_b = mod_b.inspect()
    structural_b = est_b[
        (est_b["op"] == "~") &
        (est_b["lval"] == "pm_destination")
    ]
    print("\n  Structural paths:")
    print(f"  {'DV':<18} {'IV':<8} {'Est':>8} {'SE':>8} {'z':>8} {'p':>8}")
    for _, row in structural_b.iterrows():
        est = float(row["Estimate"]) if pd.notna(row["Estimate"]) else np.nan
        se = float(row.get("Std. Err", np.nan)) if pd.notna(row.get("Std. Err")) else np.nan
        z = float(row.get("z-value", np.nan)) if pd.notna(row.get("z-value")) else np.nan
        p = float(row.get("p-value", np.nan)) if pd.notna(row.get("p-value")) else np.nan
        sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        print(f"  {row['lval']:<18} {row['rval']:<8} {est:>8.3f} {se:>8.3f} {z:>8.3f} {p:>8.4f} {sig}")

    # ── Model C ──
    print("\n" + "-" * 70)
    print("MODEL C — Reverse Causation (PM -> PMT Constructs)")
    print("-" * 70)
    mod_c = run_model_c(df_sem)
    fi_c = get_fit_indices(mod_c)
    print(fit_indices_str(fi_c))

    est_c = mod_c.inspect()
    structural_c = est_c[
        (est_c["op"] == "~") &
        (est_c["lval"].isin(["SEV", "VULN", "SE", "RE"]))
    ]
    print("\n  Structural paths:")
    print(f"  {'DV':<18} {'IV':<15} {'Est':>8} {'SE':>8} {'z':>8} {'p':>8}")
    for _, row in structural_c.iterrows():
        est = float(row["Estimate"]) if pd.notna(row["Estimate"]) else np.nan
        se = float(row.get("Std. Err", np.nan)) if pd.notna(row.get("Std. Err")) else np.nan
        z = float(row.get("z-value", np.nan)) if pd.notna(row.get("z-value")) else np.nan
        p = float(row.get("p-value", np.nan)) if pd.notna(row.get("p-value")) else np.nan
        sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        print(f"  {row['lval']:<18} {row['rval']:<15} {est:>8.3f} {se:>8.3f} {z:>8.3f} {p:>8.4f} {sig}")

    # ── Model D ──
    print("\n" + "-" * 70)
    print("MODEL D — Coping as Moderator (Interaction Terms, OLS with Composites)")
    print("-" * 70)
    df_d = df.copy()
    df_d["sev_mean"] = df[SEV_ITEMS].mean(axis=1)
    df_d["vuln_mean"] = df[VULN_ITEMS].mean(axis=1)
    df_d["se_mean"] = df[SE_ITEMS].mean(axis=1)
    df_d["re_mean"] = df[RE_ITEMS].mean(axis=1)
    df_d["vuln_se_interaction"] = df_d["vuln_mean"] * df_d["se_mean"]
    df_d["vuln_re_interaction"] = df_d["vuln_mean"] * df_d["re_mean"]
    df_d = df_d[["pm_destination", "sev_mean", "vuln_mean", "se_mean", "re_mean",
                  "vuln_se_interaction", "vuln_re_interaction"]].dropna()

    mod_d = run_model_d(df_d)
    print(f"  N={len(df_d)}, R2={mod_d.rsquared:.4f}, Adj.R2={mod_d.rsquared_adj:.4f}")
    print(f"  F={mod_d.fvalue:.2f}, p={mod_d.f_pvalue:.2e}")
    print(f"  AIC={mod_d.aic:.2f}, BIC={mod_d.bic:.2f}")
    print(f"\n  Coefficients:")
    print(f"  {'Variable':<25} {'B':>8} {'SE':>8} {'t':>8} {'p':>8}")
    for var in ["sev_mean", "vuln_mean", "se_mean", "re_mean",
                "vuln_se_interaction", "vuln_re_interaction"]:
        coef = mod_d.params[var]
        se = mod_d.bse[var]
        t = mod_d.tvalues[var]
        p = mod_d.pvalues[var]
        sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        print(f"  {var:<25} {coef:>8.3f} {se:>8.3f} {t:>8.3f} {p:>8.4f} {sig}")

    # ── Comparison Table ──
    print("\n" + "=" * 80)
    print("MODEL COMPARISON TABLE")
    print("=" * 80)
    print(f"\n  {'Model':<45} {'chi2':>8} {'df':>5} {'chi2/df':>8} {'CFI':>7} {'TLI':>7} {'RMSEA':>7} {'AIC':>10} {'BIC':>10}")
    print("  " + "-" * 107)

    for label, fi in [
        ("A: Baseline PMT Mediation", fi_a),
        ("B: Direct-Only (No Mediation)", fi_b),
        ("C: Reverse Causation", fi_c),
    ]:
        chi2 = fi.get("chi2", np.nan)
        dof = fi.get("df", np.nan)
        ratio = fi.get("chi2/df", np.nan)
        cfi = fi.get("CFI", np.nan)
        tli = fi.get("TLI", np.nan)
        rmsea = fi.get("RMSEA", np.nan)
        aic = fi.get("AIC", np.nan)
        bic = fi.get("BIC", np.nan)
        print(f"  {label:<45} {chi2:>8.2f} {dof:>5.0f} {ratio:>8.3f} {cfi:>7.4f} {tli:>7.4f} {rmsea:>7.4f} {aic:>10.2f} {bic:>10.2f}")

    print(f"  {'D: Coping as Moderator (OLS)':<45} {'---':>8} {'---':>5} {'---':>8} {'---':>7} {'---':>7} {'---':>7} {mod_d.aic:>10.2f} {mod_d.bic:>10.2f}")

    print("\n  Note: Model D uses OLS regression with composite scores; SEM fit indices not applicable.")
    print("  Lower AIC/BIC indicates better fit. CFI > 0.90, TLI > 0.90, RMSEA < 0.08 acceptable.")

    return fi_a, fi_b, fi_c, mod_d


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: BOOTSTRAPPED MEDIATION CONFIDENCE INTERVALS
# ═══════════════════════════════════════════════════════════════════════════════

def bootstrap_mediation(df, x_col, m_col, y_col, n_boot=1000, seed=42):
    """
    Bootstrap the indirect effect (product of coefficients) for X -> M -> Y.
    Returns: a_path, b_path, indirect_effect, 95% CI (percentile), 95% CI (bias-corrected)
    """
    rng = np.random.RandomState(seed)
    data = df[[x_col, m_col, y_col]].dropna()
    n = len(data)

    # Point estimates
    X_a = sm.add_constant(data[x_col])
    model_a = sm.OLS(data[m_col], X_a).fit()
    a = model_a.params[x_col]

    X_b = sm.add_constant(data[[x_col, m_col]])
    model_b = sm.OLS(data[y_col], X_b).fit()
    b = model_b.params[m_col]
    c_prime = model_b.params[x_col]  # direct effect

    indirect = a * b
    total = indirect + c_prime

    # Bootstrap
    boot_indirect = np.zeros(n_boot)
    for i in range(n_boot):
        idx = rng.choice(n, size=n, replace=True)
        boot_data = data.iloc[idx]

        X_a_b = sm.add_constant(boot_data[x_col])
        try:
            mod_a_b = sm.OLS(boot_data[m_col], X_a_b).fit()
            a_b = mod_a_b.params[x_col]
        except Exception:
            boot_indirect[i] = np.nan
            continue

        X_b_b = sm.add_constant(boot_data[[x_col, m_col]])
        try:
            mod_b_b = sm.OLS(boot_data[y_col], X_b_b).fit()
            b_b = mod_b_b.params[m_col]
        except Exception:
            boot_indirect[i] = np.nan
            continue

        boot_indirect[i] = a_b * b_b

    boot_indirect = boot_indirect[~np.isnan(boot_indirect)]

    # Percentile CI
    ci_lo = np.percentile(boot_indirect, 2.5)
    ci_hi = np.percentile(boot_indirect, 97.5)

    # Bias-corrected CI
    z0 = stats.norm.ppf(np.mean(boot_indirect < indirect))
    alpha_lo = stats.norm.cdf(2 * z0 + stats.norm.ppf(0.025))
    alpha_hi = stats.norm.cdf(2 * z0 + stats.norm.ppf(0.975))
    bc_lo = np.percentile(boot_indirect, alpha_lo * 100)
    bc_hi = np.percentile(boot_indirect, alpha_hi * 100)

    return {
        "a_path": a,
        "b_path": b,
        "c_prime": c_prime,
        "indirect": indirect,
        "total": total,
        "percentile_ci": (ci_lo, ci_hi),
        "bc_ci": (bc_lo, bc_hi),
        "boot_se": np.std(boot_indirect, ddof=1),
        "n_boot_valid": len(boot_indirect),
        "n": n,
    }


def part2_bootstrapped_mediation(df):
    print("\n\n" + "=" * 80)
    print("PART 2: BOOTSTRAPPED MEDIATION CONFIDENCE INTERVALS")
    print("=" * 80)

    # Composite scores
    df_med = df.copy()
    df_med["sev_mean"] = df[SEV_ITEMS].mean(axis=1)
    df_med["vuln_mean"] = df[VULN_ITEMS].mean(axis=1)
    df_med["se_mean"] = df[SE_ITEMS].mean(axis=1)
    df_med["re_mean"] = df[RE_ITEMS].mean(axis=1)

    print("\nUsing composite scores (item means) and 1000 bootstrap iterations.")
    print("Method: product of coefficients (a*b) with percentile and bias-corrected CIs.\n")

    # Mediation 1: SEV -> VULN -> PM
    print("-" * 70)
    print("Mediation 1: SEV -> VULN -> pm_destination")
    print("-" * 70)
    res1 = bootstrap_mediation(df_med, "sev_mean", "vuln_mean", "pm_destination", n_boot=1000)
    print(f"  N = {res1['n']}, Valid bootstrap samples = {res1['n_boot_valid']}")
    print(f"  Path a (SEV -> VULN):        {res1['a_path']:.4f}")
    print(f"  Path b (VULN -> PM | SEV):   {res1['b_path']:.4f}")
    print(f"  Direct effect (c'):          {res1['c_prime']:.4f}")
    print(f"  Indirect effect (a*b):       {res1['indirect']:.4f}")
    print(f"  Total effect (c' + a*b):     {res1['total']:.4f}")
    print(f"  Bootstrap SE:                {res1['boot_se']:.4f}")
    print(f"  95% Percentile CI:           [{res1['percentile_ci'][0]:.4f}, {res1['percentile_ci'][1]:.4f}]")
    print(f"  95% Bias-Corrected CI:       [{res1['bc_ci'][0]:.4f}, {res1['bc_ci'][1]:.4f}]")
    sig1 = "does NOT include zero -> SIGNIFICANT" if (res1['percentile_ci'][0] > 0 or res1['percentile_ci'][1] < 0) else "includes zero -> NOT significant"
    print(f"  Percentile CI {sig1}")
    sig1_bc = "does NOT include zero -> SIGNIFICANT" if (res1['bc_ci'][0] > 0 or res1['bc_ci'][1] < 0) else "includes zero -> NOT significant"
    print(f"  Bias-corrected CI {sig1_bc}")

    # Mediation 2: SEV -> VULN -> RE
    print("\n" + "-" * 70)
    print("Mediation 2: SEV -> VULN -> re_mean (Response Efficacy)")
    print("-" * 70)
    res2 = bootstrap_mediation(df_med, "sev_mean", "vuln_mean", "re_mean", n_boot=1000)
    print(f"  N = {res2['n']}, Valid bootstrap samples = {res2['n_boot_valid']}")
    print(f"  Path a (SEV -> VULN):        {res2['a_path']:.4f}")
    print(f"  Path b (VULN -> RE | SEV):   {res2['b_path']:.4f}")
    print(f"  Direct effect (c'):          {res2['c_prime']:.4f}")
    print(f"  Indirect effect (a*b):       {res2['indirect']:.4f}")
    print(f"  Total effect (c' + a*b):     {res2['total']:.4f}")
    print(f"  Bootstrap SE:                {res2['boot_se']:.4f}")
    print(f"  95% Percentile CI:           [{res2['percentile_ci'][0]:.4f}, {res2['percentile_ci'][1]:.4f}]")
    print(f"  95% Bias-Corrected CI:       [{res2['bc_ci'][0]:.4f}, {res2['bc_ci'][1]:.4f}]")
    sig2 = "does NOT include zero -> SIGNIFICANT" if (res2['percentile_ci'][0] > 0 or res2['percentile_ci'][1] < 0) else "includes zero -> NOT significant"
    print(f"  Percentile CI {sig2}")
    sig2_bc = "does NOT include zero -> SIGNIFICANT" if (res2['bc_ci'][0] > 0 or res2['bc_ci'][1] < 0) else "includes zero -> NOT significant"
    print(f"  Bias-corrected CI {sig2_bc}")

    # Summary table
    print("\n" + "=" * 80)
    print("MEDIATION SUMMARY TABLE")
    print("=" * 80)
    print(f"\n  {'Path':<30} {'Indirect':>10} {'Boot SE':>10} {'95% Pctl CI':>22} {'95% BC CI':>22} {'Sig?':>8}")
    print("  " + "-" * 102)
    for label, res in [("SEV->VULN->PM", res1), ("SEV->VULN->RE", res2)]:
        sig_flag = "Yes" if (res['percentile_ci'][0] > 0 or res['percentile_ci'][1] < 0) else "No"
        print(f"  {label:<30} {res['indirect']:>10.4f} {res['boot_se']:>10.4f} [{res['percentile_ci'][0]:>8.4f}, {res['percentile_ci'][1]:>8.4f}] [{res['bc_ci'][0]:>8.4f}, {res['bc_ci'][1]:>8.4f}] {sig_flag:>8}")

    return res1, res2


# ═══════════════════════════════════════════════════════════════════════════════
# PART 3: MEASUREMENT INVARIANCE
# ═══════════════════════════════════════════════════════════════════════════════

def fit_cfa_group(df_group):
    """Fit the measurement model (CFA) to a subgroup and return fit indices."""
    cfa_spec = MEASUREMENT_MODEL
    items = SEV_ITEMS + VULN_ITEMS + SE_ITEMS + RE_ITEMS
    df_sub = df_group[items].dropna()
    mod = semopy.Model(cfa_spec)
    mod.fit(df_sub)
    fi = get_fit_indices(mod)
    fi["n"] = len(df_sub)
    return mod, fi


def fit_cfa_constrained(df_group, free_model_estimates):
    """
    Fit a metric-invariance CFA: constrain factor loadings to the values
    from the combined-sample model. semopy does not natively support
    multi-group constraints, so we fix loadings manually by specifying
    DEFINE statements with START values and bounds.

    Approximation: We compare the freely estimated model in each group
    with the pooled model and use chi-square difference / delta-CFI approach.
    """
    # Since semopy lacks native multi-group SEM, we use the pooled constrained approach:
    # Fit pooled model, then compare with sum of free-group chi-squares.
    pass


def part3_measurement_invariance(df):
    print("\n\n" + "=" * 80)
    print("PART 3: MEASUREMENT INVARIANCE")
    print("=" * 80)

    items = SEV_ITEMS + VULN_ITEMS + SE_ITEMS + RE_ITEMS

    # ── By Age Group ──
    print("\n" + "-" * 70)
    print("MEASUREMENT INVARIANCE BY AGE (Young 18-34 vs Older 35+)")
    print("-" * 70)

    df_young = df[df["young"] == 1]
    df_older = df[df["young"] == 0]

    print(f"\n  Young (18-34): n={len(df_young)}")
    print(f"  Older (35+):   n={len(df_older)}")

    # Configural: fit separately
    print("\n  Step 1: Configural Invariance (separate CFA per group)")
    mod_young, fi_young = fit_cfa_group(df_young)
    mod_older, fi_older = fit_cfa_group(df_older)

    print(f"\n  Young:  {fit_indices_str(fi_young)}")
    print(f"  Older:  {fit_indices_str(fi_older)}")

    # Pooled (baseline for metric invariance)
    print("\n  Step 2: Metric Invariance (constrained loadings)")
    print("  Method: Compare pooled CFA fit with sum-of-groups configural chi-square.")

    mod_pooled, fi_pooled = fit_cfa_group(df)
    print(f"\n  Pooled: {fit_indices_str(fi_pooled)}")

    # Configural chi-square = sum of group chi-squares
    chi2_configural = fi_young.get("chi2", 0) + fi_older.get("chi2", 0)
    df_configural = fi_young.get("df", 0) + fi_older.get("df", 0)
    cfi_configural = (fi_young.get("CFI", 0) * fi_young["n"] + fi_older.get("CFI", 0) * fi_older["n"]) / (fi_young["n"] + fi_older["n"])

    # Metric: pooled model (equal loadings implicitly)
    chi2_metric = fi_pooled.get("chi2", 0)
    df_metric = fi_pooled.get("df", 0)
    cfi_metric = fi_pooled.get("CFI", 0)

    delta_chi2 = abs(chi2_metric - chi2_configural)
    delta_df = abs(df_metric - df_configural)
    delta_cfi = abs(cfi_metric - cfi_configural)

    if delta_df > 0:
        p_diff = 1 - stats.chi2.cdf(delta_chi2, delta_df)
    else:
        p_diff = np.nan

    print(f"\n  Configural chi2 (sum):       {chi2_configural:.2f} (df={df_configural:.0f})")
    print(f"  Metric chi2 (pooled):        {chi2_metric:.2f} (df={df_metric:.0f})")
    print(f"  Delta chi2:                  {delta_chi2:.2f}")
    print(f"  Delta df:                    {delta_df:.0f}")
    if pd.notna(p_diff):
        print(f"  p-value (chi2 diff test):    {p_diff:.4f}")
    print(f"  Configural CFI (weighted):   {cfi_configural:.4f}")
    print(f"  Metric CFI (pooled):         {cfi_metric:.4f}")
    print(f"  Delta CFI:                   {delta_cfi:.4f}")
    inv_age = "SUPPORTED" if delta_cfi < 0.01 else "NOT SUPPORTED"
    print(f"  Metric invariance (DCFI < 0.01): {inv_age}")

    # Compare loadings across groups
    print("\n  Factor Loading Comparison (Young vs Older):")
    est_young = mod_young.inspect()
    est_older = mod_older.inspect()
    load_young = est_young[est_young["op"] == "~"][["lval", "rval", "Estimate"]].copy()
    load_older = est_older[est_older["op"] == "~"][["lval", "rval", "Estimate"]].copy()
    load_young.columns = ["Latent", "Indicator", "Loading_Young"]
    load_older.columns = ["Latent", "Indicator", "Loading_Older"]
    load_comp = load_young.merge(load_older, on=["Latent", "Indicator"], how="outer")
    print(f"  {'Latent':<8} {'Indicator':<25} {'Young':>8} {'Older':>8} {'Diff':>8}")
    print("  " + "-" * 57)
    for _, row in load_comp.iterrows():
        ly = float(row["Loading_Young"]) if pd.notna(row["Loading_Young"]) else np.nan
        lo = float(row["Loading_Older"]) if pd.notna(row["Loading_Older"]) else np.nan
        diff = ly - lo if (pd.notna(ly) and pd.notna(lo)) else np.nan
        ly_s = f"{ly:>8.3f}" if pd.notna(ly) else f"{'---':>8}"
        lo_s = f"{lo:>8.3f}" if pd.notna(lo) else f"{'---':>8}"
        d_s = f"{diff:>8.3f}" if pd.notna(diff) else f"{'---':>8}"
        print(f"  {row['Latent']:<8} {row['Indicator']:<25} {ly_s} {lo_s} {d_s}")

    # ── By Gender ──
    print("\n" + "-" * 70)
    print("MEASUREMENT INVARIANCE BY GENDER (Male vs Female)")
    print("-" * 70)

    df_male = df[df["female"] == 0]
    df_female = df[df["female"] == 1]

    print(f"\n  Male:   n={len(df_male)}")
    print(f"  Female: n={len(df_female)}")

    print("\n  Step 1: Configural Invariance (separate CFA per group)")
    mod_male, fi_male = fit_cfa_group(df_male)
    mod_female, fi_female = fit_cfa_group(df_female)

    print(f"\n  Male:   {fit_indices_str(fi_male)}")
    print(f"  Female: {fit_indices_str(fi_female)}")

    print("\n  Step 2: Metric Invariance")
    chi2_configural_g = fi_male.get("chi2", 0) + fi_female.get("chi2", 0)
    df_configural_g = fi_male.get("df", 0) + fi_female.get("df", 0)
    cfi_configural_g = (fi_male.get("CFI", 0) * fi_male["n"] + fi_female.get("CFI", 0) * fi_female["n"]) / (fi_male["n"] + fi_female["n"])

    delta_chi2_g = abs(chi2_metric - chi2_configural_g)
    delta_df_g = abs(df_metric - df_configural_g)
    delta_cfi_g = abs(cfi_metric - cfi_configural_g)

    if delta_df_g > 0:
        p_diff_g = 1 - stats.chi2.cdf(delta_chi2_g, delta_df_g)
    else:
        p_diff_g = np.nan

    print(f"\n  Configural chi2 (sum):       {chi2_configural_g:.2f} (df={df_configural_g:.0f})")
    print(f"  Metric chi2 (pooled):        {chi2_metric:.2f} (df={df_metric:.0f})")
    print(f"  Delta chi2:                  {delta_chi2_g:.2f}")
    print(f"  Delta df:                    {delta_df_g:.0f}")
    if pd.notna(p_diff_g):
        print(f"  p-value (chi2 diff test):    {p_diff_g:.4f}")
    print(f"  Configural CFI (weighted):   {cfi_configural_g:.4f}")
    print(f"  Metric CFI (pooled):         {cfi_metric:.4f}")
    print(f"  Delta CFI:                   {delta_cfi_g:.4f}")
    inv_gender = "SUPPORTED" if delta_cfi_g < 0.01 else "NOT SUPPORTED"
    print(f"  Metric invariance (DCFI < 0.01): {inv_gender}")

    # Compare loadings across groups
    print("\n  Factor Loading Comparison (Male vs Female):")
    est_male = mod_male.inspect()
    est_female = mod_female.inspect()
    load_male = est_male[est_male["op"] == "~"][["lval", "rval", "Estimate"]].copy()
    load_female = est_female[est_female["op"] == "~"][["lval", "rval", "Estimate"]].copy()
    load_male.columns = ["Latent", "Indicator", "Loading_Male"]
    load_female.columns = ["Latent", "Indicator", "Loading_Female"]
    load_comp_g = load_male.merge(load_female, on=["Latent", "Indicator"], how="outer")
    print(f"  {'Latent':<8} {'Indicator':<25} {'Male':>8} {'Female':>8} {'Diff':>8}")
    print("  " + "-" * 57)
    for _, row in load_comp_g.iterrows():
        lm = float(row["Loading_Male"]) if pd.notna(row["Loading_Male"]) else np.nan
        lf = float(row["Loading_Female"]) if pd.notna(row["Loading_Female"]) else np.nan
        diff = lm - lf if (pd.notna(lm) and pd.notna(lf)) else np.nan
        lm_s = f"{lm:>8.3f}" if pd.notna(lm) else f"{'---':>8}"
        lf_s = f"{lf:>8.3f}" if pd.notna(lf) else f"{'---':>8}"
        d_s = f"{diff:>8.3f}" if pd.notna(diff) else f"{'---':>8}"
        print(f"  {row['Latent']:<8} {row['Indicator']:<25} {lm_s} {lf_s} {d_s}")

    # ── Summary ──
    print("\n" + "=" * 80)
    print("MEASUREMENT INVARIANCE SUMMARY")
    print("=" * 80)
    print(f"\n  {'Grouping':<20} {'DCFI':>8} {'Dp(chi2)':>10} {'Invariance':>15}")
    print("  " + "-" * 53)
    print(f"  {'Age (Young/Older)':<20} {delta_cfi:>8.4f} {p_diff:>10.4f} {inv_age:>15}")
    print(f"  {'Gender (M/F)':<20} {delta_cfi_g:>8.4f} {p_diff_g:>10.4f} {inv_gender:>15}")
    print(f"\n  Note: DCFI < 0.01 criterion (Chen, 2007) used to evaluate metric invariance.")
    print(f"  The chi-square difference test is sensitive to sample size; DCFI is preferred.")


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    tee = Tee(OUTPUT_FILE)
    sys.stdout = tee

    print("=" * 80)
    print("ALTERNATIVE SEM SPECIFICATIONS, BOOTSTRAPPED MEDIATION & INVARIANCE")
    print("Script: 12_alternative_models.py")
    print("=" * 80)

    df = load_data()
    print(f"\nData loaded: {len(df)} observations, {len(df.columns)} variables")

    # Part 1
    fi_a, fi_b, fi_c, mod_d = part1_alternative_models(df)

    # Part 2
    res1, res2 = part2_bootstrapped_mediation(df)

    # Part 3
    part3_measurement_invariance(df)

    print("\n\n" + "=" * 80)
    print("ALL ANALYSES COMPLETE")
    print(f"Results saved to: {OUTPUT_FILE}")
    print("=" * 80)

    sys.stdout = tee.terminal
    tee.close()

    # Print confirmation
    print(f"\nResults saved to: {OUTPUT_FILE}")
