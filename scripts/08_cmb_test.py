"""
Common Method Bias (CMB) testing.

1. Harman's Single Factor Test — if a single factor explains >50% of variance, CMB is a concern
2. CFA comparison — single-factor vs four-factor model (chi-square difference test)
"""

import pandas as pd
import numpy as np
from scipy import stats
import semopy
import os
import warnings
warnings.filterwarnings("ignore")

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "processed")
TABLE_DIR = os.path.join(os.path.dirname(__file__), "..", "output", "tables")


def load_data():
    df = pd.read_csv(os.path.join(DATA_DIR, "survey_pmt_clean.csv"))
    return df


def harmans_single_factor(df):
    """
    Harman's single factor test: run unrotated EFA and check if
    first factor explains >50% of total variance.
    """
    print("=" * 60)
    print("HARMAN'S SINGLE FACTOR TEST")
    print("=" * 60)

    items = [
        "sev_temperature", "sev_wildfires", "sev_drought", "sev_floods", "sev_landscape",
        "vuln_impact", "vuln_sustainability", "vuln_awareness",
        "se_recycling", "se_energy", "se_waste", "se_transport", "se_accommodation",
        "re_individual", "re_opportunities", "re_attract",
    ]

    data = df[items].dropna()
    print(f"\n  N = {len(data)}, k = {len(items)} items")

    # Compute correlation matrix
    corr = data.corr()

    # Eigenvalue decomposition
    eigenvalues = np.linalg.eigvalsh(corr.values)
    eigenvalues = np.sort(eigenvalues)[::-1]

    total_var = eigenvalues.sum()
    first_factor_var = eigenvalues[0] / total_var * 100

    print(f"\n  Eigenvalues (top 6):")
    for i, ev in enumerate(eigenvalues[:6]):
        pct = ev / total_var * 100
        cumul = sum(eigenvalues[:i+1]) / total_var * 100
        print(f"    Factor {i+1}: {ev:.3f}  ({pct:.1f}%)  Cumulative: {cumul:.1f}%")

    print(f"\n  First factor explains: {first_factor_var:.1f}% of total variance")
    if first_factor_var < 50:
        print(f"  RESULT: No CMB concern (< 50% threshold)")
    else:
        print(f"  RESULT: CMB may be present (>= 50% threshold)")

    return first_factor_var


def cfa_single_vs_four(df):
    """
    Compare single-factor CFA model with four-factor model.
    Significant chi-square difference confirms four factors are distinct.
    """
    print("\n" + "=" * 60)
    print("CFA MODEL COMPARISON: SINGLE vs FOUR-FACTOR")
    print("=" * 60)

    items = [
        "sev_temperature", "sev_wildfires", "sev_drought", "sev_floods", "sev_landscape",
        "vuln_impact", "vuln_sustainability", "vuln_awareness",
        "se_recycling", "se_energy", "se_waste", "se_transport", "se_accommodation",
        "re_individual", "re_opportunities", "re_attract",
    ]
    data = df[items].dropna()

    # Four-factor model (our theoretical model)
    four_factor = """
    SEV =~ sev_temperature + sev_wildfires + sev_drought + sev_floods + sev_landscape
    VULN =~ vuln_impact + vuln_sustainability + vuln_awareness
    SE =~ se_recycling + se_energy + se_waste + se_transport + se_accommodation
    RE =~ re_individual + re_opportunities + re_attract
    """

    # Single-factor model (all items load on one factor)
    single_factor = """
    CMB =~ sev_temperature + sev_wildfires + sev_drought + sev_floods + sev_landscape + vuln_impact + vuln_sustainability + vuln_awareness + se_recycling + se_energy + se_waste + se_transport + se_accommodation + re_individual + re_opportunities + re_attract
    """

    # Fit four-factor
    mod4 = semopy.Model(four_factor)
    mod4.fit(data)
    fit4 = semopy.calc_stats(mod4)

    # Fit single-factor
    mod1 = semopy.Model(single_factor)
    mod1.fit(data)
    fit1 = semopy.calc_stats(mod1)

    print(f"\n  {'Model':<20} {'chi2':>10} {'df':>6} {'CFI':>8} {'TLI':>8} {'RMSEA':>8}")
    print("  " + "-" * 60)
    for name, fit in [("Single-factor", fit1), ("Four-factor", fit4)]:
        chi2 = fit["chi2"].iloc[0]
        dof = fit["dof"].iloc[0] if "dof" in fit.columns else "?"
        cfi = fit["CFI"].iloc[0]
        tli = fit["TLI"].iloc[0]
        rmsea = fit["RMSEA"].iloc[0]
        print(f"  {name:<20} {chi2:>10.2f} {str(dof):>6} {cfi:>8.3f} {tli:>8.3f} {rmsea:>8.3f}")

    # Chi-square difference
    chi2_1 = fit1["chi2"].iloc[0]
    chi2_4 = fit4["chi2"].iloc[0]
    dof_1 = fit1["dof"].iloc[0] if "dof" in fit1.columns else 104  # 16*17/2 - 16 = 120, single = 104
    dof_4 = fit4["dof"].iloc[0] if "dof" in fit4.columns else 98

    delta_chi2 = chi2_1 - chi2_4
    delta_df = dof_1 - dof_4
    if delta_df > 0:
        p_value = 1 - stats.chi2.cdf(delta_chi2, delta_df)
        print(f"\n  Chi-square difference: {delta_chi2:.2f}, df={delta_df}, p={p_value:.6f}")
        if p_value < 0.001:
            print(f"  RESULT: Four-factor model significantly better than single-factor (p<0.001)")
            print(f"  Conclusion: CMB does not account for the factor structure")
    else:
        print(f"\n  Delta chi2={delta_chi2:.2f}, delta_df={delta_df}")

    return fit1, fit4


if __name__ == "__main__":
    df = load_data()

    first_factor_pct = harmans_single_factor(df)
    fit1, fit4 = cfa_single_vs_four(df)

    print("\n" + "=" * 60)
    print("CMB ASSESSMENT COMPLETE")
    print("=" * 60)
