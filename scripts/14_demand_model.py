"""
Tourism demand model: climate severity (wildfire) as regressor.

Estimates log-linear tourism demand functions for Greece (2018-2024)
using EFFIS wildfire data as a climate severity proxy. Also computes
WTP monetization from the survey ordered logit results.

LIMITATION: Only 7 annual observations (5 excluding COVID years),
so all regression results are illustrative / descriptive rather than
inferentially robust. This is explicitly noted in the output.
"""

import pandas as pd
import numpy as np
import statsmodels.api as sm
import os
import sys
from io import StringIO

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
DATA_RAW = os.path.join(BASE_DIR, "data", "raw")
DATA_PROC = os.path.join(BASE_DIR, "data", "processed")
OUTPUT_DIR = os.path.join(BASE_DIR, "output", "tables")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Capture all output
output = StringIO()


def log(msg=""):
    print(msg)
    output.write(msg + "\n")


# ── 1. Load and merge data ─────────────────────────────────────────────

# Eurostat monthly arrivals
arrivals = pd.read_csv(os.path.join(DATA_RAW, "eurostat_arrivals_greece.csv"))
arrivals["date"] = pd.to_datetime(arrivals["time_label"], format="%Y-%m")
arrivals["year"] = arrivals["date"].dt.year
arrivals["month"] = arrivals["date"].dt.month

# Summer arrivals: June (6) through September (9)
summer = arrivals[arrivals["month"].isin([6, 7, 8, 9])].copy()
summer_annual = summer.groupby("year")["value"].sum().reset_index()
summer_annual.columns = ["year", "summer_arrivals"]

# EFFIS wildfire data
fires = pd.read_csv(os.path.join(DATA_RAW, "effis_fires_greece.csv"))
fires = fires[["year", "burned_area_ha", "number_of_fires"]].copy()

# Merge
df = pd.merge(summer_annual, fires, on="year", how="inner")
df = df.sort_values("year").reset_index(drop=True)

# Derived variables
df["log_arrivals"] = np.log(df["summer_arrivals"])
df["log_burned"] = np.log(df["burned_area_ha"])
df["trend"] = df["year"] - df["year"].min()
df["post_covid"] = (df["year"] >= 2022).astype(int)
df["covid"] = df["year"].isin([2020, 2021]).astype(int)

# Lagged burned area
df["burned_area_lag1"] = df["burned_area_ha"].shift(1)
df["log_burned_lag1"] = np.log(df["burned_area_lag1"].where(df["burned_area_lag1"] > 0))

# Growth rates (YoY)
df["arrivals_growth"] = df["summer_arrivals"].pct_change()
df["burned_change"] = df["burned_area_ha"].pct_change()

log("=" * 72)
log("TOURISM DEMAND MODEL: CLIMATE SEVERITY (WILDFIRE) AS REGRESSOR")
log("=" * 72)
log()

log("─── Raw Data ───")
log(df[["year", "summer_arrivals", "burned_area_ha", "number_of_fires"]].to_string(index=False))
log()

# ── 2. Main model: log(arrivals) ~ log(burned) + trend + covid ─────────

log("=" * 72)
log("MODEL 1: Log-log specification (all years, COVID dummy)")
log("  DV: log(summer_arrivals)")
log("  IVs: log(burned_area_ha), trend, covid_dummy")
log("=" * 72)

y = df["log_arrivals"]
X = df[["log_burned", "trend", "covid"]].copy()
X = sm.add_constant(X)

# OLS with HAC (Newey-West) standard errors
# maxlags = floor(4*(T/100)^(2/9)) but with T=7 this gives ~1
model1 = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": 1})
log(model1.summary().as_text())
log()

# ── 2b. Excluding COVID years ──────────────────────────────────────────

log("=" * 72)
log("MODEL 1b: Log-log specification (excluding 2020-2021)")
log("  DV: log(summer_arrivals)")
log("  IVs: log(burned_area_ha), trend")
log("  N = 5 observations (severe small-sample caveat)")
log("=" * 72)

mask_no_covid = ~df["year"].isin([2020, 2021])
y_nc = df.loc[mask_no_covid, "log_arrivals"]
X_nc = df.loc[mask_no_covid, ["log_burned", "trend"]].copy()
X_nc = sm.add_constant(X_nc)

model1b = sm.OLS(y_nc, X_nc).fit(cov_type="HAC", cov_kwds={"maxlags": 1})
log(model1b.summary().as_text())
log()

# ── 3. Robustness: levels specification ────────────────────────────────

log("=" * 72)
log("MODEL 2: Burned area in levels (robustness)")
log("  DV: log(summer_arrivals)")
log("  IVs: burned_area_ha (in hectares), trend, covid_dummy")
log("=" * 72)

X2 = df[["burned_area_ha", "trend", "covid"]].copy()
X2 = sm.add_constant(X2)

model2 = sm.OLS(y, X2).fit(cov_type="HAC", cov_kwds={"maxlags": 1})
log(model2.summary().as_text())
log()

# ── 4. Lagged fires model ─────────────────────────────────────────────

log("=" * 72)
log("MODEL 3: Lagged burned area (fires in t affect arrivals in t+1?)")
log("  DV: log(summer_arrivals)")
log("  IVs: log(burned_area_ha, t-1), trend, covid_dummy")
log("  N = 6 (first obs dropped due to lag)")
log("=" * 72)

df_lag = df.dropna(subset=["log_burned_lag1"]).copy()
y3 = df_lag["log_arrivals"]
X3 = df_lag[["log_burned_lag1", "trend", "covid"]].copy()
X3 = sm.add_constant(X3)

model3 = sm.OLS(y3, X3).fit(cov_type="HAC", cov_kwds={"maxlags": 1})
log(model3.summary().as_text())
log()

# ── 5. Growth rate model ──────────────────────────────────────────────

log("=" * 72)
log("MODEL 4: Growth rates")
log("  DV: YoY arrivals growth rate")
log("  IVs: YoY burned area change rate, covid_dummy")
log("=" * 72)

df_gr = df.dropna(subset=["arrivals_growth", "burned_change"]).copy()
y4 = df_gr["arrivals_growth"]
X4 = df_gr[["burned_change", "covid"]].copy()
X4 = sm.add_constant(X4)

model4 = sm.OLS(y4, X4).fit(cov_type="HAC", cov_kwds={"maxlags": 1})
log(model4.summary().as_text())
log()

# ── 6. Summary table of key coefficients ──────────────────────────────

log("=" * 72)
log("SUMMARY: Key Burned-Area Coefficients Across Specifications")
log("=" * 72)

summary_rows = []
for name, mod, var in [
    ("M1: log-log (all, COVID dummy)", model1, "log_burned"),
    ("M1b: log-log (excl. COVID)", model1b, "log_burned"),
    ("M2: levels (all, COVID dummy)", model2, "burned_area_ha"),
    ("M3: lagged log-log", model3, "log_burned_lag1"),
    ("M4: growth rates", model4, "burned_change"),
]:
    coef = mod.params[var]
    se = mod.bse[var]
    pval = mod.pvalues[var]
    summary_rows.append({
        "Model": name,
        "Variable": var,
        "Coef": f"{coef:.6f}",
        "SE (HAC)": f"{se:.6f}",
        "p-value": f"{pval:.4f}",
        "Significant (5%)": "Yes" if pval < 0.05 else "No",
        "R-squared": f"{mod.rsquared:.4f}",
        "N": int(mod.nobs),
    })

summary_df = pd.DataFrame(summary_rows)
log(summary_df.to_string(index=False))
log()

# ── 7. Interpretation ─────────────────────────────────────────────────

log("=" * 72)
log("INTERPRETATION")
log("=" * 72)

coef_m1 = model1.params["log_burned"]
p_m1 = model1.pvalues["log_burned"]
log(f"  Model 1 (log-log, all years): A 1% increase in burned area is")
log(f"  associated with a {coef_m1:.4f}% change in summer arrivals (p={p_m1:.4f}).")

coef_m1b = model1b.params["log_burned"]
p_m1b = model1b.pvalues["log_burned"]
log(f"  Model 1b (excl. COVID): elasticity = {coef_m1b:.4f} (p={p_m1b:.4f}).")

coef_m3 = model3.params["log_burned_lag1"]
p_m3 = model3.pvalues["log_burned_lag1"]
log(f"  Model 3 (lagged): A 1% increase in burned area in year t is")
log(f"  associated with a {coef_m3:.4f}% change in arrivals in t+1 (p={p_m3:.4f}).")
log()

# ── 8. WTP monetization ───────────────────────────────────────────────

log("=" * 72)
log("WTP MONETIZATION (from survey ordered logit)")
log("=" * 72)

# Load survey data
survey = pd.read_csv(os.path.join(DATA_PROC, "survey_pmt_clean.csv"))
wtp = survey["pm_wtp"].dropna()

log(f"\n  WTP variable: pm_wtp (4-point ordinal)")
log(f"  Total valid responses: {len(wtp)}")
log()

# Distribution
wtp_labels = {1: "None (0%)", 2: "Up to 10%", 3: "10-20%", 4: "Over 20%"}
wtp_dist = wtp.value_counts().sort_index()
wtp_pct = (wtp_dist / len(wtp) * 100).round(1)

log("  WTP Distribution:")
log("  " + "-" * 45)
for cat in sorted(wtp_labels.keys()):
    count = wtp_dist.get(cat, 0)
    pct = wtp_pct.get(cat, 0.0)
    log(f"    {cat} = {wtp_labels[cat]:15s}:  n={count:4d}  ({pct:5.1f}%)")
log("  " + "-" * 45)
log(f"    Mean WTP category: {wtp.mean():.2f}")
log(f"    Median WTP category: {wtp.median():.1f}")
log()

# Ordered logit result
OR_re = 1.8711  # response_efficacy OR from ordered logit
log(f"  Ordered logit result (from 13_vuln_sensitivity / ordered_logit_wtp.csv):")
log(f"    response_efficacy OR = {OR_re:.4f} (p < 0.001)")
log(f"    => A one-unit increase in response efficacy is associated with")
log(f"       {OR_re:.2f}x higher odds of being in a higher WTP category.")
log()

# Monetization
# Greek median household disposable income ~€20,000 (ELSTAT 2022)
# Average tourism expenditure per trip in Greece: ~€750 per person per trip
# (Bank of Greece, Balance of Payments data; OECD Tourism Trends 2023)
MEDIAN_INCOME = 20_000
AVG_TRIP_EXPENDITURE = 750  # per person per trip

# WTP premium midpoints (% of trip cost the tourist would pay extra)
wtp_midpoints = {1: 0.00, 2: 0.05, 3: 0.15, 4: 0.25}

log("  Monetization assumptions:")
log(f"    Median Greek household disposable income: €{MEDIAN_INCOME:,.0f}")
log(f"    Average tourism expenditure per trip: €{AVG_TRIP_EXPENDITURE:,.0f}")
log(f"    WTP category midpoints: None=0%, Up to 10%=5%, 10-20%=15%, Over 20%=25%")
log()

# Expected WTP premium (weighted by distribution)
expected_premium_pct = sum(
    wtp_midpoints[cat] * (wtp_dist.get(cat, 0) / len(wtp))
    for cat in wtp_midpoints
)
expected_premium_euro = expected_premium_pct * AVG_TRIP_EXPENDITURE

log("  Expected WTP premium (weighted by sample distribution):")
log(f"    E[WTP premium] = {expected_premium_pct*100:.2f}% of trip cost")
log(f"    E[WTP premium] = €{expected_premium_euro:.2f} per trip")
log()

# Per-category monetization
log("  Per-category monetary WTP:")
for cat in sorted(wtp_midpoints.keys()):
    premium = wtp_midpoints[cat] * AVG_TRIP_EXPENDITURE
    log(f"    Cat {cat} ({wtp_labels[cat]:15s}): {wtp_midpoints[cat]*100:5.1f}% => €{premium:6.2f} per trip")
log()

# Effect of response efficacy shift
# If response_efficacy increases by 1 unit, odds of higher WTP category
# increase by factor 1.87. We can compute the implied shift in expected
# WTP using the observed category distribution.
# For simplicity: compute the proportion-weighted expected premium at
# baseline vs shifted distribution (conceptual illustration)
log("  Impact of response efficacy (conceptual):")
log(f"    Baseline E[WTP premium] = €{expected_premium_euro:.2f} per trip")
log(f"    With OR={OR_re:.2f} for response efficacy, a 1-unit increase in")
log(f"    response efficacy shifts the WTP distribution upward, increasing")
log(f"    the odds of being in each higher category by {(OR_re-1)*100:.0f}%.")
log()

# Compute shifted distribution using proportional odds assumption
# P(Y >= j | X+1) / P(Y < j | X+1) = OR * P(Y >= j | X) / P(Y < j | X)
# Baseline cumulative probabilities
probs_base = np.array([wtp_dist.get(c, 0) / len(wtp) for c in [1, 2, 3, 4]])
cum_base = np.cumsum(probs_base)  # P(Y <= j)

# Under proportional odds, shifting X by 1 unit:
# odds_new(Y <= j) = odds_base(Y <= j) / OR  (since higher X -> higher Y)
cum_shifted = np.zeros(4)
for j in range(3):  # j=0,1,2 (last cumulative is always 1)
    odds_base = cum_base[j] / (1 - cum_base[j]) if cum_base[j] < 1 else 1e6
    odds_new = odds_base / OR_re  # dividing because higher RE -> higher WTP
    cum_shifted[j] = odds_new / (1 + odds_new)
cum_shifted[3] = 1.0

probs_shifted = np.diff(np.concatenate([[0], cum_shifted]))
probs_shifted = np.maximum(probs_shifted, 0)  # numerical safety
probs_shifted = probs_shifted / probs_shifted.sum()  # renormalize

expected_premium_shifted = sum(
    wtp_midpoints[c + 1] * probs_shifted[c] for c in range(4)
)
expected_premium_shifted_euro = expected_premium_shifted * AVG_TRIP_EXPENDITURE

log("  Shifted WTP distribution (response_efficacy + 1 unit):")
for i, cat in enumerate([1, 2, 3, 4]):
    log(f"    Cat {cat}: {probs_base[i]*100:5.1f}% -> {probs_shifted[i]*100:5.1f}%")
log()
log(f"    E[WTP premium] shifts from €{expected_premium_euro:.2f} to €{expected_premium_shifted_euro:.2f}")
log(f"    Marginal WTP increase: €{expected_premium_shifted_euro - expected_premium_euro:.2f} per trip")
log(f"    => A 1-unit increase in response efficacy is associated with")
log(f"       an additional €{expected_premium_shifted_euro - expected_premium_euro:.2f} WTP premium per trip")
log(f"       (≈{(expected_premium_shifted_euro - expected_premium_euro) / AVG_TRIP_EXPENDITURE * 100:.2f}% of average trip cost)")
log()

# ── 9. Limitations ────────────────────────────────────────────────────

log("=" * 72)
log("LIMITATIONS")
log("=" * 72)
log("""
  1. SEVERE SMALL-SAMPLE PROBLEM: The demand model uses only 7 annual
     observations (2018-2024), or 5 excluding COVID years. With k=3-4
     regressors, degrees of freedom are critically low (df=1-3).
     Standard asymptotic inference (t-tests, F-tests) is unreliable.
     Results should be interpreted as descriptive correlations, not
     causal estimates.

  2. OMITTED VARIABLES: A proper tourism demand function would include
     relative prices (CPI ratio, exchange rates), origin-country GDP,
     marketing expenditure, air connectivity, competing destinations'
     fire severity, etc. The coefficients here are likely biased.

  3. TEMPORAL AGGREGATION: Annual data masks within-season dynamics.
     A fire in August may not affect June-July arrivals. Monthly or
     weekly panel data would be more informative.

  4. ENDOGENEITY: Tourism infrastructure and fire prevention may be
     co-determined. Arrivals data includes domestic tourists who may
     respond differently to fires than international visitors.

  5. WTP MONETIZATION: Based on stated preferences (hypothetical bias).
     The midpoint assumption for WTP categories introduces measurement
     error. The €750 average trip expenditure is an approximation.

  6. COVID CONFOUNDING: The 2020-2021 observations are driven almost
     entirely by pandemic restrictions, making it impossible to
     identify fire effects in those years.
""")

# ── Save output ───────────────────────────────────────────────────────

output_path = os.path.join(OUTPUT_DIR, "demand_model.txt")
with open(output_path, "w") as f:
    f.write(output.getvalue())

log(f"\nResults saved to: {output_path}")
