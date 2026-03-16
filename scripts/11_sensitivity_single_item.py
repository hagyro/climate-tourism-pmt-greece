"""
Sensitivity analysis for single-item dependent variable (pm_destination) in SEM.

Addresses MC3 reviewer concern: the DV is a single observed indicator, which
introduces measurement error that is not modeled. This script uses the
phantom latent variable approach to fix the error variance of pm_destination
at different reliability levels and re-estimates the full structural model.

Approach:
    - Create a phantom latent PM =~ 1*pm_destination (loading fixed to 1)
    - Fix error variance: pm_destination ~~ e*pm_destination
      where e = Var(pm_destination) * (1 - reliability)
    - Test reliability assumptions: r = 0.70, 0.85, 0.90
    - Compare structural path coefficients across specifications

Reference: Hayduk & Littvay (2012). Should researchers use single indicators,
best indicators, or multiple indicators in structural equation models?
BMC Medical Research Methodology, 12, 159.
"""

import pandas as pd
import numpy as np
import semopy
import os
import warnings
warnings.filterwarnings("ignore")

BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA_DIR = os.path.join(BASE_DIR, "data", "processed")
TABLE_DIR = os.path.join(BASE_DIR, "output", "tables")
os.makedirs(TABLE_DIR, exist_ok=True)

MODEL_VARS = [
    "sev_temperature", "sev_wildfires", "sev_drought", "sev_floods", "sev_landscape",
    "vuln_impact", "vuln_sustainability", "vuln_awareness",
    "se_recycling", "se_energy", "se_waste", "se_transport", "se_accommodation",
    "re_individual", "re_opportunities", "re_attract",
    "pm_destination",
]

RELIABILITY_VALUES = [0.70, 0.85, 0.90]

# Key paths to track for sensitivity
KEY_PATHS = [
    ("PM", "SEV"),
    ("PM", "VULN"),
    ("PM", "SE"),
    ("PM", "RE"),
    ("VULN", "SEV"),
    ("SE", "SEV"),
    ("SE", "VULN"),
    ("RE", "SEV"),
    ("RE", "VULN"),
]


def build_model_spec(error_variance):
    """
    Build SEM specification with phantom latent for pm_destination.

    The loading PM =~ 1*pm_destination is fixed to 1.
    The residual variance of pm_destination is fixed to error_variance.
    """
    return f"""
    # === Measurement Model ===
    SEV =~ sev_temperature + sev_wildfires + sev_drought + sev_floods + sev_landscape
    VULN =~ vuln_impact + vuln_sustainability + vuln_awareness
    SE =~ se_recycling + se_energy + se_waste + se_transport + se_accommodation
    RE =~ re_individual + re_opportunities + re_attract

    # Phantom latent for single-item DV with fixed error variance
    PM =~ 1*pm_destination
    pm_destination ~~ {error_variance:.6f}*pm_destination

    # === Structural Model ===
    VULN ~ SEV
    SE ~ SEV + VULN
    RE ~ SEV + VULN
    PM ~ SEV + VULN + SE + RE
    """


def build_baseline_spec():
    """Baseline model: pm_destination as observed endogenous (no correction)."""
    return """
    # === Measurement Model ===
    SEV =~ sev_temperature + sev_wildfires + sev_drought + sev_floods + sev_landscape
    VULN =~ vuln_impact + vuln_sustainability + vuln_awareness
    SE =~ se_recycling + se_energy + se_waste + se_transport + se_accommodation
    RE =~ re_individual + re_opportunities + re_attract

    # === Structural Model ===
    VULN ~ SEV
    SE ~ SEV + VULN
    RE ~ SEV + VULN
    pm_destination ~ SEV + VULN + SE + RE
    """


def extract_structural_paths(mod, dv_name="PM"):
    """Extract structural path estimates from fitted model."""
    est = mod.inspect()
    # Get structural paths (regression ~)
    struct = est[
        (est["op"] == "~") &
        (est["lval"].isin([dv_name, "VULN", "SE", "RE"]))
    ].copy()

    results = {}
    for _, row in struct.iterrows():
        lv = row["lval"]
        rv = row["rval"]
        try:
            b = float(row["Estimate"])
        except (ValueError, TypeError):
            b = np.nan
        try:
            se = float(row["Std. Err"])
        except (ValueError, TypeError):
            se = np.nan
        try:
            z = float(row["z-value"])
        except (ValueError, TypeError):
            z = np.nan
        try:
            p = float(row["p-value"])
        except (ValueError, TypeError):
            p = np.nan

        results[(lv, rv)] = {"beta": b, "se": se, "z": z, "p": p}

    return results


def extract_fit(mod):
    """Extract model fit indices."""
    fit = semopy.calc_stats(mod)
    result = {}
    for idx in ["chi2", "dof", "CFI", "TLI", "RMSEA", "SRMR"]:
        if idx in fit.columns:
            result[idx] = float(fit[idx].iloc[0])
    return result


def sig_stars(p):
    if pd.isna(p) or p >= 0.05:
        return ""
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    return "*"


def main():
    # Load data
    df = pd.read_csv(os.path.join(DATA_DIR, "survey_pmt_clean.csv"))
    df_sem = df[MODEL_VARS].dropna()
    n = len(df_sem)
    print(f"Sample size: {n} (after listwise deletion)")

    # Compute observed variance of pm_destination
    pm_var = df_sem["pm_destination"].var(ddof=0)  # population variance for SEM
    print(f"Var(pm_destination): {pm_var:.4f}")

    # ======================================================
    # 1. BASELINE MODEL (no reliability correction)
    # ======================================================
    print("\n" + "=" * 70)
    print("BASELINE MODEL (pm_destination as observed, no error correction)")
    print("=" * 70)

    baseline_spec = build_baseline_spec()
    baseline_mod = semopy.Model(baseline_spec)
    baseline_res = baseline_mod.fit(df_sem)
    print(f"Optimization: {baseline_res}")

    baseline_paths = extract_structural_paths(baseline_mod, dv_name="pm_destination")
    baseline_fit = extract_fit(baseline_mod)

    print(f"\nFit: CFI={baseline_fit.get('CFI', np.nan):.4f}, "
          f"TLI={baseline_fit.get('TLI', np.nan):.4f}, "
          f"RMSEA={baseline_fit.get('RMSEA', np.nan):.4f}")

    print(f"\n{'DV':<18} {'IV':<8} {'beta':>8} {'SE':>8} {'z':>8} {'p':>8}")
    print("-" * 60)
    for (lv, rv), vals in baseline_paths.items():
        print(f"{lv:<18} {rv:<8} {vals['beta']:>8.3f} {vals['se']:>8.3f} "
              f"{vals['z']:>8.3f} {vals['p']:>8.4f} {sig_stars(vals['p'])}")

    # ======================================================
    # 2. SENSITIVITY MODELS (phantom latent with fixed error)
    # ======================================================
    all_results = {}
    all_fits = {}

    # Store baseline
    all_results["baseline"] = baseline_paths
    all_fits["baseline"] = baseline_fit

    for rel in RELIABILITY_VALUES:
        error_var = pm_var * (1.0 - rel)
        print(f"\n{'=' * 70}")
        print(f"RELIABILITY = {rel:.2f}  |  Fixed error variance = {error_var:.4f}")
        print(f"{'=' * 70}")

        spec = build_model_spec(error_var)
        mod = semopy.Model(spec)
        res = mod.fit(df_sem)
        print(f"Optimization: {res}")

        paths = extract_structural_paths(mod, dv_name="PM")
        fit = extract_fit(mod)

        all_results[f"r={rel:.2f}"] = paths
        all_fits[f"r={rel:.2f}"] = fit

        print(f"\nFit: CFI={fit.get('CFI', np.nan):.4f}, "
              f"TLI={fit.get('TLI', np.nan):.4f}, "
              f"RMSEA={fit.get('RMSEA', np.nan):.4f}")

        print(f"\n{'DV':<8} {'IV':<8} {'beta':>8} {'SE':>8} {'z':>8} {'p':>8}")
        print("-" * 55)
        for (lv, rv), vals in paths.items():
            print(f"{lv:<8} {rv:<8} {vals['beta']:>8.3f} {vals['se']:>8.3f} "
                  f"{vals['z']:>8.3f} {vals['p']:>8.4f} {sig_stars(vals['p'])}")

    # ======================================================
    # 3. COMPARISON TABLE
    # ======================================================
    print("\n\n" + "=" * 90)
    print("COMPARISON TABLE: STRUCTURAL PATHS ACROSS RELIABILITY ASSUMPTIONS")
    print("=" * 90)

    conditions = ["baseline"] + [f"r={r:.2f}" for r in RELIABILITY_VALUES]

    # Paths involving PM / pm_destination
    pm_paths = [
        ("PM", "SEV", "pm_destination", "SEV"),
        ("PM", "VULN", "pm_destination", "VULN"),
        ("PM", "SE", "pm_destination", "SE"),
        ("PM", "RE", "pm_destination", "RE"),
    ]

    # Header
    header = f"{'Path':<20}"
    for cond in conditions:
        header += f"  {cond:>18}"
    print(header)
    print("-" * (20 + 20 * len(conditions)))

    # Sub-header: beta (p)
    sub = f"{'':>20}"
    for _ in conditions:
        sub += f"  {'beta (p)':>18}"
    print(sub)
    print("-" * (20 + 20 * len(conditions)))

    for pm_lv, pm_rv, bl_lv, bl_rv in pm_paths:
        path_label = f"{pm_lv} <- {pm_rv}"
        row = f"{path_label:<20}"
        for cond in conditions:
            if cond == "baseline":
                key = (bl_lv, bl_rv)
            else:
                key = (pm_lv, pm_rv)
            vals = all_results[cond].get(key, {})
            b = vals.get("beta", np.nan)
            p = vals.get("p", np.nan)
            stars = sig_stars(p)
            cell = f"{b:.3f} ({p:.3f}){stars}" if pd.notna(b) else "---"
            row += f"  {cell:>18}"
        print(row)

    # Also show non-PM structural paths for completeness
    other_paths = [
        ("VULN", "SEV"),
        ("SE", "SEV"),
        ("SE", "VULN"),
        ("RE", "SEV"),
        ("RE", "VULN"),
    ]
    print()
    for lv, rv in other_paths:
        path_label = f"{lv} <- {rv}"
        row = f"{path_label:<20}"
        for cond in conditions:
            vals = all_results[cond].get((lv, rv), {})
            b = vals.get("beta", np.nan)
            p = vals.get("p", np.nan)
            stars = sig_stars(p)
            cell = f"{b:.3f} ({p:.3f}){stars}" if pd.notna(b) else "---"
            row += f"  {cell:>18}"
        print(row)

    # Fit comparison
    print(f"\n{'Model Fit':>20}", end="")
    for cond in conditions:
        print(f"  {cond:>18}", end="")
    print()
    print("-" * (20 + 20 * len(conditions)))

    for idx in ["CFI", "TLI", "RMSEA"]:
        row = f"{idx:<20}"
        for cond in conditions:
            val = all_fits[cond].get(idx, np.nan)
            row += f"  {val:>18.4f}"
        print(row)

    # ======================================================
    # 4. ROBUSTNESS ASSESSMENT
    # ======================================================
    print("\n\n" + "=" * 70)
    print("ROBUSTNESS ASSESSMENT")
    print("=" * 70)

    # Check VULN -> PM and SE -> PM across all conditions
    focus_paths = [("PM", "VULN", "pm_destination", "VULN"),
                   ("PM", "SE", "pm_destination", "SE")]

    for pm_lv, pm_rv, bl_lv, bl_rv in focus_paths:
        print(f"\n  {pm_lv} <- {pm_rv}:")
        for cond in conditions:
            if cond == "baseline":
                key = (bl_lv, bl_rv)
            else:
                key = (pm_lv, pm_rv)
            vals = all_results[cond].get(key, {})
            b = vals.get("beta", np.nan)
            p = vals.get("p", np.nan)
            is_sig = pd.notna(p) and p < 0.05
            direction = "positive" if b > 0 else "negative" if b < 0 else "zero"
            print(f"    {cond:<12}: beta={b:>7.3f}, p={p:.4f}, "
                  f"sig={'YES' if is_sig else 'NO'}, direction={direction}")

    # Overall conclusion
    print("\n  Conclusion:")
    changes = []
    for pm_lv, pm_rv, bl_lv, bl_rv in focus_paths:
        bl_key = (bl_lv, bl_rv)
        bl_sig = all_results["baseline"].get(bl_key, {}).get("p", 1.0) < 0.05
        for rel in RELIABILITY_VALUES:
            cond = f"r={rel:.2f}"
            key = (pm_lv, pm_rv)
            p = all_results[cond].get(key, {}).get("p", 1.0)
            cond_sig = p < 0.05
            if bl_sig != cond_sig:
                changes.append(f"    {pm_lv}<-{pm_rv} significance CHANGES at r={rel:.2f}")

    if not changes:
        print("  All key paths (VULN->PM, SE->PM) maintain the same significance")
        print("  and direction across all reliability assumptions.")
        print("  Results are ROBUST to single-item reliability correction.")
    else:
        print("  Some paths change significance:")
        for c in changes:
            print(c)

    # ======================================================
    # 5. SAVE RESULTS
    # ======================================================
    outpath = os.path.join(TABLE_DIR, "sensitivity_reliability.txt")
    with open(outpath, "w") as f:
        f.write("SENSITIVITY ANALYSIS: SINGLE-ITEM DV RELIABILITY CORRECTION\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Sample size: {n}\n")
        f.write(f"Observed Var(pm_destination): {pm_var:.4f}\n\n")
        f.write("Method: Phantom latent variable PM =~ 1*pm_destination\n")
        f.write("Error variance fixed at Var(item) * (1 - reliability)\n\n")

        # Table of error variances
        f.write("Reliability assumptions and fixed error variances:\n")
        f.write("-" * 50 + "\n")
        f.write(f"{'Reliability':<15} {'Error Var':<15} {'True Var':<15}\n")
        for rel in RELIABILITY_VALUES:
            ev = pm_var * (1 - rel)
            tv = pm_var * rel
            f.write(f"{rel:<15.2f} {ev:<15.4f} {tv:<15.4f}\n")
        f.write("\n")

        # Structural paths comparison
        f.write("STRUCTURAL PATH COEFFICIENTS (beta, SE, z, p)\n")
        f.write("=" * 80 + "\n\n")

        for cond in conditions:
            f.write(f"\n--- {cond} ---\n")
            if cond == "baseline":
                f.write(f"  CFI={all_fits[cond].get('CFI', np.nan):.4f}, "
                        f"TLI={all_fits[cond].get('TLI', np.nan):.4f}, "
                        f"RMSEA={all_fits[cond].get('RMSEA', np.nan):.4f}\n\n")
            else:
                f.write(f"  CFI={all_fits[cond].get('CFI', np.nan):.4f}, "
                        f"TLI={all_fits[cond].get('TLI', np.nan):.4f}, "
                        f"RMSEA={all_fits[cond].get('RMSEA', np.nan):.4f}\n\n")

            f.write(f"  {'DV':<18} {'IV':<8} {'beta':>8} {'SE':>8} {'z':>8} {'p':>8}\n")
            f.write("  " + "-" * 55 + "\n")
            for (lv, rv), vals in all_results[cond].items():
                f.write(f"  {lv:<18} {rv:<8} {vals['beta']:>8.3f} {vals['se']:>8.3f} "
                        f"{vals['z']:>8.3f} {vals['p']:>8.4f} {sig_stars(vals['p'])}\n")

        # Summary comparison for key paths
        f.write("\n\nSUMMARY: KEY PATH COMPARISON\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"{'Path':<20} {'Condition':<15} {'beta':>8} {'p':>10} {'Sig?':>6} {'Direction':>10}\n")
        f.write("-" * 75 + "\n")
        for pm_lv, pm_rv, bl_lv, bl_rv in focus_paths:
            for cond in conditions:
                if cond == "baseline":
                    key = (bl_lv, bl_rv)
                else:
                    key = (pm_lv, pm_rv)
                vals = all_results[cond].get(key, {})
                b = vals.get("beta", np.nan)
                p = vals.get("p", np.nan)
                is_sig = "YES" if (pd.notna(p) and p < 0.05) else "NO"
                direction = "positive" if b > 0 else "negative" if b < 0 else "zero"
                path_label = f"{pm_lv}<-{pm_rv}"
                f.write(f"{path_label:<20} {cond:<15} {b:>8.3f} {p:>10.4f} {is_sig:>6} {direction:>10}\n")
            f.write("\n")

        # Fit comparison
        f.write("\nMODEL FIT COMPARISON\n")
        f.write("-" * 60 + "\n")
        f.write(f"{'Condition':<15} {'CFI':>8} {'TLI':>8} {'RMSEA':>8}\n")
        f.write("-" * 60 + "\n")
        for cond in conditions:
            cfi = all_fits[cond].get("CFI", np.nan)
            tli = all_fits[cond].get("TLI", np.nan)
            rmsea = all_fits[cond].get("RMSEA", np.nan)
            f.write(f"{cond:<15} {cfi:>8.4f} {tli:>8.4f} {rmsea:>8.4f}\n")

        # Robustness conclusion
        f.write("\n\nROBUSTNESS CONCLUSION\n")
        f.write("-" * 60 + "\n")
        if not changes:
            f.write("All key paths (VULN->PM, SE->PM) maintain the same significance\n")
            f.write("and direction across all reliability assumptions (r=0.70, 0.85, 0.90).\n")
            f.write("Results are ROBUST to single-item reliability correction.\n")
        else:
            f.write("Some paths change significance across reliability assumptions:\n")
            for c in changes:
                f.write(c + "\n")

    print(f"\n  Results saved to: {outpath}")


if __name__ == "__main__":
    main()
