"""
Sensitivity analysis for VULN and RE construct specifications.

Addresses MC6: VULN has low AVE (0.352) and CR (0.581) driven by weak
vuln_awareness loading (0.22). Tests whether dropping vuln_awareness
(and optionally re_opportunities) improves measurement and structural results.

Models:
  - Original: Full measurement model
  - Revised-VULN: Drop vuln_awareness from VULN
  - Revised-Both: Drop vuln_awareness from VULN + re_opportunities from RE
"""

import pandas as pd
import numpy as np
import semopy
from scipy import stats
import os
import sys
import warnings
warnings.filterwarnings("ignore")

BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA_DIR = os.path.join(BASE_DIR, "data", "processed")
TABLE_DIR = os.path.join(BASE_DIR, "output", "tables")
os.makedirs(TABLE_DIR, exist_ok=True)

OUTPUT_FILE = os.path.join(TABLE_DIR, "vuln_sensitivity.txt")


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


# ── Construct definitions for each model variant ──

MODELS = {
    "Original": {
        "constructs": {
            "SEV": ["sev_temperature", "sev_wildfires", "sev_drought", "sev_floods", "sev_landscape"],
            "VULN": ["vuln_impact", "vuln_sustainability", "vuln_awareness"],
            "SE": ["se_recycling", "se_energy", "se_waste", "se_transport", "se_accommodation"],
            "RE": ["re_individual", "re_opportunities", "re_attract"],
        },
    },
    "Revised-VULN": {
        "constructs": {
            "SEV": ["sev_temperature", "sev_wildfires", "sev_drought", "sev_floods", "sev_landscape"],
            "VULN": ["vuln_impact", "vuln_sustainability"],
            "SE": ["se_recycling", "se_energy", "se_waste", "se_transport", "se_accommodation"],
            "RE": ["re_individual", "re_opportunities", "re_attract"],
        },
    },
    "Revised-Both": {
        "constructs": {
            "SEV": ["sev_temperature", "sev_wildfires", "sev_drought", "sev_floods", "sev_landscape"],
            "VULN": ["vuln_impact", "vuln_sustainability"],
            "SE": ["se_recycling", "se_energy", "se_waste", "se_transport", "se_accommodation"],
            "RE": ["re_individual", "re_attract"],
        },
    },
}


def build_cfa_spec(constructs):
    """Build CFA model specification string."""
    lines = []
    for lv, items in constructs.items():
        lines.append(f"    {lv} =~ {' + '.join(items)}")
    return "\n".join(lines)


def build_sem_spec(constructs):
    """Build full SEM specification string."""
    measurement = build_cfa_spec(constructs)
    structural = """
    # Structural model
    VULN ~ SEV
    SE ~ SEV + VULN
    RE ~ SEV + VULN
    pm_destination ~ SEV + VULN + SE + RE
    """
    return measurement + "\n" + structural


def safe_float(val, default=np.nan):
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def get_fit_indices(mod):
    """Extract standard fit indices from a semopy model."""
    fit = semopy.calc_stats(mod)
    result = {}
    for col in fit.columns:
        result[col] = safe_float(fit[col].iloc[0])
    # Standardize key names
    out = {}
    key_map = {"chi2": "chi2", "DoF": "df", "dof": "df", "CFI": "CFI",
               "TLI": "TLI", "RMSEA": "RMSEA", "SRMR": "SRMR",
               "AIC": "AIC", "BIC": "BIC"}
    for col, key in key_map.items():
        if col in result:
            out[key] = result[col]
    if "chi2" in out and "df" in out and out["df"] > 0:
        out["chi2/df"] = out["chi2"] / out["df"]
    return out


def get_standardized_loadings(model, df_used, constructs):
    """Extract standardized factor loadings from fitted model."""
    estimates = model.inspect()
    loadings_df = estimates[estimates["op"] == "~"].copy()

    construct_set = set(constructs.keys())
    all_indicators = set(item for items in constructs.values() for item in items)

    # Try standardized solution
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

        if raw_lval in construct_set and raw_rval in all_indicators:
            lv, ind = raw_lval, raw_rval
        elif raw_rval in construct_set and raw_lval in all_indicators:
            lv, ind = raw_rval, raw_lval
        else:
            continue

        if has_std and std_est is not None:
            match = std_est[(std_est["lval"] == raw_lval) &
                           (std_est["rval"] == raw_rval) &
                           (std_est["op"] == "~")]
            if len(match) > 0:
                std_val = safe_float(match["Est. Std"].iloc[0])
                if not np.isnan(std_val):
                    std_loadings[(lv, ind)] = std_val
                    continue

        # Fallback: manual standardization
        unstd = safe_float(row["Estimate"])
        if not np.isnan(unstd):
            var_section = estimates[(estimates["op"] == "~~") &
                                   (estimates["lval"] == estimates["rval"])]
            latent_var_row = var_section[var_section["lval"] == lv]
            latent_var = safe_float(latent_var_row["Estimate"].iloc[0]) if len(latent_var_row) > 0 else 1.0
            obs_var = df_used[ind].var()
            std_val = unstd * np.sqrt(abs(latent_var)) / np.sqrt(obs_var)
            std_loadings[(lv, ind)] = std_val

    return std_loadings


def compute_ave_cr(std_loadings, constructs):
    """Compute AVE and CR for each construct from standardized loadings."""
    results = {}
    for construct, items in constructs.items():
        lambdas = []
        for item in items:
            key = (construct, item)
            if key in std_loadings:
                lambdas.append(std_loadings[key])

        if len(lambdas) == 0:
            results[construct] = {"AVE": np.nan, "CR": np.nan, "n_items": 0, "loadings": {}}
            continue

        lambdas = np.array(lambdas)
        squared = lambdas ** 2
        error_vars = 1 - squared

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


def get_structural_paths(model, constructs):
    """Extract structural path coefficients."""
    estimates = model.inspect()
    construct_set = set(constructs.keys())
    endogenous = {"pm_destination", "VULN", "SE", "RE"}

    structural = estimates[
        (estimates["op"] == "~") &
        (estimates["lval"].isin(endogenous)) &
        (~estimates["rval"].isin(set(item for items in constructs.values() for item in items)))
    ].copy()

    paths = []
    for _, row in structural.iterrows():
        est = safe_float(row["Estimate"])
        se = safe_float(row.get("Std. Err", np.nan))
        z = safe_float(row.get("z-value", np.nan))
        p = safe_float(row.get("p-value", np.nan))
        paths.append({
            "DV": row["lval"],
            "IV": row["rval"],
            "Estimate": est,
            "SE": se,
            "z": z,
            "p": p,
        })
    return pd.DataFrame(paths)


def load_data():
    df = pd.read_csv(os.path.join(DATA_DIR, "survey_pmt_clean.csv"))
    return df


def run_analysis(df, model_name, constructs):
    """Run CFA + SEM for a given model specification."""
    print(f"\n{'=' * 70}")
    print(f"  MODEL: {model_name}")
    print(f"{'=' * 70}")

    all_items = [item for items in constructs.values() for item in items]
    all_vars = all_items + ["pm_destination"]

    df_clean = df[all_vars].dropna()
    n = len(df_clean)
    print(f"\n  Sample size (listwise): {n}")

    # ── CFA ──
    print(f"\n  --- CFA ---")
    cfa_spec = build_cfa_spec(constructs)
    cfa_mod = semopy.Model(cfa_spec)
    cfa_res = cfa_mod.fit(df_clean[all_items])
    cfa_fit = get_fit_indices(cfa_mod)

    print(f"  Optimization: {cfa_res}")
    for k in ["chi2", "df", "chi2/df", "CFI", "TLI", "RMSEA", "SRMR", "AIC", "BIC"]:
        if k in cfa_fit:
            if k == "df":
                print(f"    {k:<10}: {cfa_fit[k]:.0f}")
            else:
                print(f"    {k:<10}: {cfa_fit[k]:.4f}")

    # Standardized loadings
    std_loadings = get_standardized_loadings(cfa_mod, df_clean, constructs)
    print(f"\n  Standardized Factor Loadings:")
    print(f"    {'Construct':<8} {'Indicator':<25} {'Loading':>10}")
    print(f"    {'-' * 43}")
    for construct, items in constructs.items():
        for item in items:
            key = (construct, item)
            lam = std_loadings.get(key, np.nan)
            flag = " *WEAK*" if abs(lam) < 0.4 else ""
            print(f"    {construct:<8} {item:<25} {lam:>10.4f}{flag}")

    # AVE / CR
    ave_cr = compute_ave_cr(std_loadings, constructs)
    print(f"\n  Construct Reliability:")
    print(f"    {'Construct':<8} {'Items':>6} {'AVE':>8} {'CR':>8} {'AVE>=0.5':>10} {'CR>=0.7':>9}")
    print(f"    {'-' * 49}")
    for construct in constructs:
        ac = ave_cr[construct]
        ave_ok = "Yes" if ac["AVE"] >= 0.5 else "NO"
        cr_ok = "Yes" if ac["CR"] >= 0.7 else "NO"
        print(f"    {construct:<8} {ac['n_items']:>6} {ac['AVE']:>8.3f} {ac['CR']:>8.3f} {ave_ok:>10} {cr_ok:>9}")

    # ── SEM ──
    print(f"\n  --- Full Structural SEM ---")
    sem_spec = build_sem_spec(constructs)
    sem_mod = semopy.Model(sem_spec)
    sem_res = sem_mod.fit(df_clean)
    sem_fit = get_fit_indices(sem_mod)

    print(f"  Optimization: {sem_res}")
    for k in ["chi2", "df", "chi2/df", "CFI", "TLI", "RMSEA", "SRMR", "AIC", "BIC"]:
        if k in sem_fit:
            if k == "df":
                print(f"    {k:<10}: {sem_fit[k]:.0f}")
            else:
                print(f"    {k:<10}: {sem_fit[k]:.4f}")

    # Structural paths
    paths = get_structural_paths(sem_mod, constructs)
    print(f"\n  Structural Path Coefficients:")
    print(f"    {'DV':<18} {'IV':<10} {'Est':>8} {'SE':>8} {'z':>8} {'p':>8}")
    print(f"    {'-' * 62}")
    for _, row in paths.iterrows():
        p = row["p"]
        sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        est_s = f"{row['Estimate']:>8.3f}" if pd.notna(row["Estimate"]) else f"{'---':>8}"
        se_s = f"{row['SE']:>8.3f}" if pd.notna(row["SE"]) else f"{'---':>8}"
        z_s = f"{row['z']:>8.3f}" if pd.notna(row["z"]) else f"{'---':>8}"
        p_s = f"{p:>8.4f}" if pd.notna(p) else f"{'---':>8}"
        print(f"    {row['DV']:<18} {row['IV']:<10} {est_s} {se_s} {z_s} {p_s} {sig}")

    return {
        "name": model_name,
        "n": n,
        "cfa_fit": cfa_fit,
        "sem_fit": sem_fit,
        "ave_cr": ave_cr,
        "std_loadings": std_loadings,
        "paths": paths,
    }


def print_comparison_table(results_list):
    """Print side-by-side comparison of all models."""
    print(f"\n\n{'=' * 90}")
    print("COMPARISON TABLE: Original vs Revised-VULN vs Revised-Both")
    print(f"{'=' * 90}")

    model_names = [r["name"] for r in results_list]

    # ── CFA Fit ──
    print(f"\n  --- CFA Model Fit ---")
    print(f"    {'Index':<12}", end="")
    for name in model_names:
        print(f"  {name:>15}", end="")
    print()
    print(f"    {'-' * (12 + 17 * len(model_names))}")

    for k in ["chi2", "df", "chi2/df", "CFI", "TLI", "RMSEA", "SRMR", "AIC", "BIC"]:
        print(f"    {k:<12}", end="")
        for r in results_list:
            val = r["cfa_fit"].get(k, np.nan)
            if k == "df":
                print(f"  {val:>15.0f}", end="")
            else:
                print(f"  {val:>15.4f}", end="")
        print()

    # ── SEM Fit ──
    print(f"\n  --- SEM Model Fit ---")
    print(f"    {'Index':<12}", end="")
    for name in model_names:
        print(f"  {name:>15}", end="")
    print()
    print(f"    {'-' * (12 + 17 * len(model_names))}")

    for k in ["chi2", "df", "chi2/df", "CFI", "TLI", "RMSEA", "SRMR", "AIC", "BIC"]:
        print(f"    {k:<12}", end="")
        for r in results_list:
            val = r["sem_fit"].get(k, np.nan)
            if k == "df":
                print(f"  {val:>15.0f}", end="")
            else:
                print(f"  {val:>15.4f}", end="")
        print()

    # ── AVE & CR ──
    print(f"\n  --- AVE and CR by Construct ---")
    for construct in ["SEV", "VULN", "SE", "RE"]:
        print(f"\n    {construct}:")
        print(f"      {'Metric':<8}", end="")
        for name in model_names:
            print(f"  {name:>15}", end="")
        print()

        # AVE
        print(f"      {'AVE':<8}", end="")
        for r in results_list:
            val = r["ave_cr"][construct]["AVE"]
            flag = "" if val >= 0.5 else " !"
            print(f"  {val:>14.3f}{flag}", end="")
        print()

        # CR
        print(f"      {'CR':<8}", end="")
        for r in results_list:
            val = r["ave_cr"][construct]["CR"]
            flag = "" if val >= 0.7 else " !"
            print(f"  {val:>14.3f}{flag}", end="")
        print()

        # Items
        print(f"      {'Items':<8}", end="")
        for r in results_list:
            val = r["ave_cr"][construct]["n_items"]
            print(f"  {val:>15}", end="")
        print()

    # ── Structural Path Coefficients ──
    print(f"\n  --- Structural Path Coefficients (SEM) ---")

    # Collect all unique DV-IV pairs
    all_path_keys = []
    for r in results_list:
        for _, row in r["paths"].iterrows():
            key = (row["DV"], row["IV"])
            if key not in all_path_keys:
                all_path_keys.append(key)

    print(f"    {'Path':<25}", end="")
    for name in model_names:
        print(f"  {name:>15}", end="")
    print()
    print(f"    {'-' * (25 + 17 * len(model_names))}")

    for dv, iv in all_path_keys:
        label = f"{dv} <- {iv}"
        print(f"    {label:<25}", end="")
        for r in results_list:
            match = r["paths"][(r["paths"]["DV"] == dv) & (r["paths"]["IV"] == iv)]
            if len(match) > 0:
                est = match["Estimate"].iloc[0]
                p = match["p"].iloc[0]
                sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
                print(f"  {est:>11.3f}{sig:>4}", end="")
            else:
                print(f"  {'---':>15}", end="")
        print()

    # ── Key Findings ──
    print(f"\n  --- Key Findings ---")
    orig = results_list[0]
    rev_vuln = results_list[1]
    rev_both = results_list[2]

    print(f"\n  1. VULN construct:")
    print(f"     Original:      AVE={orig['ave_cr']['VULN']['AVE']:.3f}, CR={orig['ave_cr']['VULN']['CR']:.3f} (3 items)")
    print(f"     Revised-VULN:  AVE={rev_vuln['ave_cr']['VULN']['AVE']:.3f}, CR={rev_vuln['ave_cr']['VULN']['CR']:.3f} (2 items)")
    print(f"     Revised-Both:  AVE={rev_both['ave_cr']['VULN']['AVE']:.3f}, CR={rev_both['ave_cr']['VULN']['CR']:.3f} (2 items)")

    vuln_ave_ok = rev_vuln["ave_cr"]["VULN"]["AVE"] >= 0.5
    vuln_cr_ok = rev_vuln["ave_cr"]["VULN"]["CR"] >= 0.7
    print(f"     Dropping vuln_awareness: AVE >= 0.5? {'YES' if vuln_ave_ok else 'NO'}  |  CR >= 0.7? {'YES' if vuln_cr_ok else 'NO'}")

    print(f"\n  2. RE construct:")
    print(f"     Original:      AVE={orig['ave_cr']['RE']['AVE']:.3f}, CR={orig['ave_cr']['RE']['CR']:.3f} (3 items)")
    print(f"     Revised-Both:  AVE={rev_both['ave_cr']['RE']['AVE']:.3f}, CR={rev_both['ave_cr']['RE']['CR']:.3f} (2 items)")

    re_ave_ok = rev_both["ave_cr"]["RE"]["AVE"] >= 0.5
    re_cr_ok = rev_both["ave_cr"]["RE"]["CR"] >= 0.7
    print(f"     Dropping re_opportunities: AVE >= 0.5? {'YES' if re_ave_ok else 'NO'}  |  CR >= 0.7? {'YES' if re_cr_ok else 'NO'}")

    # Compare SEM fit
    print(f"\n  3. SEM Fit Comparison:")
    for k in ["CFI", "TLI", "RMSEA", "chi2/df"]:
        vals = [r["sem_fit"].get(k, np.nan) for r in results_list]
        print(f"     {k:<10}: ", end="")
        for i, v in enumerate(vals):
            print(f"{model_names[i]}={v:.4f}  ", end="")
        print()

    # Substantive conclusions
    print(f"\n  4. Substantive stability of structural paths:")
    for dv, iv in all_path_keys:
        sigs = []
        ests = []
        for r in results_list:
            match = r["paths"][(r["paths"]["DV"] == dv) & (r["paths"]["IV"] == iv)]
            if len(match) > 0:
                p = match["p"].iloc[0]
                est = match["Estimate"].iloc[0]
                sigs.append(p < 0.05)
                ests.append(est)
            else:
                sigs.append(None)
                ests.append(None)

        if all(s is not None for s in sigs):
            consistent = all(s == sigs[0] for s in sigs)
            status = "STABLE" if consistent else "CHANGED"
            est_range = [e for e in ests if e is not None]
            print(f"     {dv} <- {iv}: {status}", end="")
            print(f"  (range: {min(est_range):.3f} to {max(est_range):.3f})")

    print(f"\n  Note: '!' flags indicate AVE < 0.5 or CR < 0.7 (below threshold).")
    print(f"  Significance: *** p<0.001, ** p<0.01, * p<0.05")


if __name__ == "__main__":
    tee = Tee(OUTPUT_FILE)
    sys.stdout = tee

    print("=" * 90)
    print("VULN SENSITIVITY ANALYSIS — Measurement Model Robustness")
    print("Script: 13_vuln_sensitivity.py")
    print("Addresses MC6: VULN low AVE/CR due to weak vuln_awareness loading")
    print("=" * 90)

    df = load_data()
    print(f"\nData loaded: {len(df)} observations, {len(df.columns)} variables")

    # Run all three model variants
    results = []
    for model_name, spec in MODELS.items():
        r = run_analysis(df, model_name, spec["constructs"])
        results.append(r)

    # Print comparison table
    print_comparison_table(results)

    print(f"\n\n{'=' * 90}")
    print("ANALYSIS COMPLETE")
    print(f"Results saved to: {OUTPUT_FILE}")
    print(f"{'=' * 90}")

    sys.stdout = tee.terminal
    tee.close()
    print(f"\nResults saved to: {OUTPUT_FILE}")
