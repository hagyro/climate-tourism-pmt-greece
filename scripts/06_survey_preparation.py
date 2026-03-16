"""
Prepare survey data for SEM analysis.

Steps:
1. Load raw survey data
2. Recode all variables to numeric
3. Map to PMT constructs
4. Export clean dataset for R (lavaan)
5. Descriptive statistics and reliability (Cronbach's alpha)
"""

import pandas as pd
import numpy as np
from scipy import stats
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
RAW_DIR = os.path.join(DATA_DIR, "raw")
PROC_DIR = os.path.join(DATA_DIR, "processed")
TABLE_DIR = os.path.join(os.path.dirname(__file__), "..", "output", "tables")
os.makedirs(PROC_DIR, exist_ok=True)
os.makedirs(TABLE_DIR, exist_ok=True)


def load_survey():
    """Load and recode the raw survey data."""
    df = pd.read_excel(os.path.join(RAW_DIR, "Climate_Tourism_Survey_Responses_English.xlsx"))
    print(f"Loaded {len(df)} rows, {len(df.columns)} columns")
    return df


def recode_demographics(df):
    """Recode Greek-language demographic responses to English numeric codes."""

    # Age mapping
    age_map = {
        "18-24": 1, "25-34": 2, "35-44": 3,
        "45-54": 4, "55-64": 5, "65 και άνω": 6,
    }

    # Gender
    gender_map = {"Άνδρας": 1, "Γυναίκα": 2, "Άλλο": 3}

    # Education
    edu_map = {
        "Ανώτερη δευτεροβάθμια εκπαίδευση (Γενικό ή Τεχνικό Λύκειο)": 1,
        "Ανώτατη εκπαίδευση (Πανεπιστημιακός/η, Τεχνολογικός/ή ή άλλος τύπος Ανώτατης Εκπαίδευσης)": 2,
        "Μεταπτυχιακός ή Διδακτορικός τίτλος": 3,
    }

    # Marital status
    marital_map = {
        "Ελεύθερος/η": 1,  # Single
        "Παντρεμένος/η χωρίς παιδιά": 2,  # Married no children
        "Παντρεμένος/η με παιδιά": 3,  # Married with children
        "Διαζευγμένος/η": 4,  # Divorced
        "Χήρος/α": 5,  # Widowed
        "Άλλο": 6,  # Other
    }

    # Employment
    employ_map = {
        "Άνεργος/η": 1,  # Unemployed
        "Φοιτητής/ρια": 2,  # Student
        "Εργαζόμενος/η με μερική απασχόληση": 3,  # Part-time
        "Εργαζόμενος/η με πλήρη απασχόληση": 4,  # Full-time
        "Αυτοαπασχολούμενος/η": 5,  # Self-employed
        "Συνταξιούχος": 6,  # Retired
        "Άλλο": 7,  # Other
    }

    # Income
    income_map = {
        "Κάτω από 15.000 € ετησίως": 1,
        "15.000 - 24.999 € ετησίως": 2,
        "25.000 - 49.999 € ετησίως": 3,
        "50.000 - 69.999 € ετησίως": 4,
        "70.000 € ή άνω ετησίως": 5,
        "Προτιμώ να μην απαντήσω": np.nan,
    }

    # WTP
    wtp_map = {
        "Ίδια τιμή": 1,  # Same price
        "Έως και 10% επιπλέον": 2,  # Up to 10% more
        "11-30% επιπλέον": 3,  # 11-30% more
        "31-50% επιπλέον": 4,  # 31-50% more
        "Άλλο": np.nan,  # Other (ambiguous)
    }

    # Get column names for demographics
    cols = df.columns.tolist()

    # Col 57 = Age (index 56), Col 58 = Gender (57), Col 59 = Education (58)
    # Col 60 = Marital (59), Col 61 = Employment (60), Col 62 = Income (61)
    age_col = cols[56]
    gender_col = cols[57]
    edu_col = cols[58]
    marital_col = cols[59]
    employ_col = cols[60]
    income_col = cols[61]

    # WTP col 55 (index 54)
    wtp_col = cols[54]

    # Attraction to sustainable practices col 56 (index 55)
    attract_col = cols[55]

    df["age"] = df[age_col].map(age_map)
    df["gender"] = df[gender_col].map(gender_map)
    df["education"] = df[edu_col].map(edu_map)
    df["marital_status"] = df[marital_col].map(marital_map)
    df["employment"] = df[employ_col].map(employ_map)
    df["income"] = df[income_col].map(income_map)
    df["wtp"] = df[wtp_col].map(wtp_map)
    df["attract_sustainable"] = df[attract_col]

    return df


def create_clean_dataset(df):
    """Create analysis-ready dataset with PMT variable names."""

    cols = df.columns.tolist()

    clean = pd.DataFrame()

    # --- Destination choice factors ---
    clean["dest_cost"] = df["Cost Influence"]
    clean["dest_climate"] = df["Climate Influence"]
    clean["dest_accommodation"] = df["Accommodation Influence"]
    clean["dest_sports"] = df["Sports Facilities Influence"]
    clean["dest_beaches"] = df["Beaches Influence"]
    clean["dest_culture"] = df["Cultural Heritage Influence"]
    clean["dest_access"] = df["Accessibility Influence"]
    clean["dest_safety"] = df["Safety Influence"]

    # --- Tourism type preferences ---
    clean["pref_summer"] = df["Summer Tourism Preference"]
    clean["pref_winter"] = df["Winter Tourism Preference"]
    clean["pref_educational"] = df["Educational Tourism Preference"]
    clean["pref_gastronomy"] = df["Gastronomy Preference"]
    clean["pref_cultural"] = df["Cultural Tourism Preference"]
    clean["pref_city"] = df["City Tourism Preference"]
    clean["pref_sports"] = df["Sports Tourism Preference"]
    clean["pref_eco"] = df["Ecotourism Preference"]
    clean["pref_agro"] = df["Agrotourism Preference"]
    clean["pref_religious"] = df["Religious Tourism Preference"]

    # --- PMT: Perceived Severity (climate threats in Greece) ---
    clean["sev_sealevel"] = df[cols[28]]      # Sea level rise
    clean["sev_wildfires"] = df[cols[29]]      # Wildfires
    clean["sev_floods"] = df[cols[30]]         # Floods
    clean["sev_landscape"] = df[cols[31]]      # Landscape changes
    clean["sev_drought"] = df[cols[32]]        # Drought
    clean["sev_temperature"] = df[cols[33]]    # Temperature rise

    # --- PMT: Perceived Vulnerability (climate impact on tourism) ---
    clean["vuln_awareness"] = df["Climate Crisis Awareness"]
    clean["vuln_impact"] = df["Perceived Climate Impact on Tourism"]
    clean["vuln_sustainability"] = df["Perceived Threat to Destination Sustainability"]
    clean["vuln_industry_response"] = df[cols[37]]  # Industry response
    clean["vuln_natural"] = df[cols[38]]       # Impact on natural attractions
    clean["vuln_summer"] = df[cols[39]]        # Impact on summer destinations
    clean["vuln_winter"] = df[cols[40]]        # Impact on winter destinations
    clean["vuln_heritage"] = df[cols[41]]      # Impact on cultural heritage
    clean["vuln_gastro"] = df[cols[42]]        # Impact on gastronomy tourism
    clean["vuln_educational"] = df[cols[43]]   # Impact on educational tourism
    clean["vuln_eco"] = df[cols[44]]           # Impact on ecotourism
    clean["vuln_religious"] = df[cols[45]]     # Impact on religious tourism

    # --- PMT: Self-Efficacy (sustainable behavior measures) ---
    clean["se_accommodation"] = df[cols[48]]   # Eco-friendly accommodation
    clean["se_transport"] = df[cols[49]]       # Public/non-motorized transport
    clean["se_waste"] = df[cols[50]]           # Minimizing waste
    clean["se_recycling"] = df[cols[51]]       # Recycling
    clean["se_energy"] = df[cols[52]]          # Reducing energy consumption

    # --- PMT: Response Efficacy ---
    clean["re_individual"] = df[cols[46]]      # Individual impact through travel
    clean["re_opportunities"] = df[cols[47]]   # New tourism opportunities from crisis
    clean["re_attract"] = df["attract_sustainable"]  # Attraction to sustainable practices

    # --- PMT: Protection Motivation (DVs) ---
    clean["pm_destination"] = df["Climate Crisis Influence on Destination Choice"]
    clean["pm_wtp"] = df["wtp"]

    # --- PMT: Adaptation Awareness ---
    clean["adapt_awareness"] = df[cols[34]]    # Awareness of adapted destinations

    # --- Climate change causes (control/additional) ---
    clean["cause_resources"] = df["Cause: Overuse of Natural Resources"]
    clean["cause_fossil"] = df["Cause: Fossil Fuel Overuse"]
    clean["cause_pollution"] = df["Cause: Excessive Pollution"]
    clean["cause_pesticides"] = df["Cause: Overuse of Pesticides & Fertilizers"]
    clean["cause_greenhouse"] = df["Cause: Greenhouse Effect"]
    clean["cause_deforestation"] = df["Cause: Deforestation"]
    clean["cause_consumption"] = df["Cause: Overconsumption"]

    # --- Demographics ---
    clean["age"] = df["age"]
    clean["gender"] = df["gender"]
    clean["education"] = df["education"]
    clean["marital_status"] = df["marital_status"]
    clean["employment"] = df["employment"]
    clean["income"] = df["income"]

    # Binary demographics for SEM
    clean["female"] = (df["gender"] == 2).astype(int)
    clean["young"] = (df["age"].isin([1, 2])).astype(int)  # 18-34
    clean["high_edu"] = (df["education"] == 3).astype(int)  # Postgrad/PhD

    return clean


def compute_cronbach_alpha(df, items):
    """Compute Cronbach's alpha for a set of items."""
    k = len(items)
    if k < 2:
        return np.nan
    item_data = df[items].dropna()
    if len(item_data) < 10:
        return np.nan
    item_vars = item_data.var(axis=0, ddof=1)
    total_var = item_data.sum(axis=1).var(ddof=1)
    alpha = (k / (k - 1)) * (1 - item_vars.sum() / total_var)
    return alpha


def reliability_analysis(clean):
    """Compute Cronbach's alpha for each PMT construct."""
    constructs = {
        "Perceived Severity": [c for c in clean.columns if c.startswith("sev_")],
        "Perceived Vulnerability (core)": ["vuln_awareness", "vuln_impact", "vuln_sustainability"],
        "Perceived Vulnerability (impacts)": [c for c in clean.columns
                                               if c.startswith("vuln_") and c not in
                                               ["vuln_awareness", "vuln_impact",
                                                "vuln_sustainability", "vuln_industry_response"]],
        "Self-Efficacy": [c for c in clean.columns if c.startswith("se_")],
        "Response Efficacy": [c for c in clean.columns if c.startswith("re_")],
        "Climate Causes": [c for c in clean.columns if c.startswith("cause_")],
    }

    print("\n  PMT Construct Reliability (Cronbach's Alpha):")
    print("  " + "=" * 55)
    results = []
    for name, items in constructs.items():
        alpha = compute_cronbach_alpha(clean, items)
        n_items = len(items)
        print(f"  {name:<35} k={n_items}  alpha={alpha:.3f}")
        results.append({"construct": name, "n_items": n_items, "alpha": round(alpha, 3)})

    return pd.DataFrame(results)


def descriptive_statistics(clean):
    """Generate descriptive statistics table for all PMT variables."""
    # Select Likert items only
    likert_cols = [c for c in clean.columns
                   if c.startswith(("sev_", "vuln_", "se_", "re_", "pm_", "dest_", "cause_"))
                   and clean[c].dtype in ['int64', 'float64', 'Int64']]

    desc = clean[likert_cols].describe().T[["count", "mean", "std", "min", "max"]]
    desc["skewness"] = clean[likert_cols].skew()
    desc["kurtosis"] = clean[likert_cols].kurtosis()
    desc = desc.round(3)

    outpath = os.path.join(TABLE_DIR, "descriptive_statistics.csv")
    desc.to_csv(outpath)
    print(f"\n  Descriptive statistics saved to {outpath}")
    print(f"  Variables: {len(desc)}")

    # Print key PMT variables
    print("\n  Key PMT Variables (Mean, SD):")
    print("  " + "-" * 50)
    for prefix, label in [("sev_", "Severity"), ("vuln_", "Vulnerability"),
                          ("se_", "Self-Efficacy"), ("re_", "Response Efficacy"),
                          ("pm_", "Protection Motivation")]:
        cols = [c for c in likert_cols if c.startswith(prefix)]
        if cols:
            print(f"\n  {label}:")
            for c in cols:
                row = desc.loc[c]
                print(f"    {c:<30} M={row['mean']:.2f}  SD={row['std']:.2f}")

    return desc


def correlation_matrix(clean):
    """Compute inter-construct correlation matrix."""
    # Create composite scores for each construct
    composites = pd.DataFrame()
    composites["severity"] = clean[[c for c in clean.columns if c.startswith("sev_")]].mean(axis=1)
    composites["vulnerability"] = clean[["vuln_awareness", "vuln_impact", "vuln_sustainability"]].mean(axis=1)
    composites["self_efficacy"] = clean[[c for c in clean.columns if c.startswith("se_")]].mean(axis=1)
    composites["response_efficacy"] = clean[[c for c in clean.columns if c.startswith("re_")]].mean(axis=1)
    composites["protection_motivation"] = clean["pm_destination"]
    composites["wtp"] = clean["pm_wtp"]

    corr = composites.corr().round(3)
    outpath = os.path.join(TABLE_DIR, "construct_correlations.csv")
    corr.to_csv(outpath)

    print("\n  Inter-Construct Correlations:")
    print(corr.to_string())

    return corr


if __name__ == "__main__":
    print("=" * 60)
    print("SURVEY DATA PREPARATION FOR SEM")
    print("=" * 60)

    print("\n1. Loading raw data...")
    df = load_survey()

    print("\n2. Recoding demographics...")
    df = recode_demographics(df)

    print("\n3. Creating clean PMT dataset...")
    clean = create_clean_dataset(df)
    print(f"  Shape: {clean.shape}")
    print(f"  Missing values per column (max): {clean.isnull().sum().max()}")

    # Save for R
    outpath = os.path.join(PROC_DIR, "survey_pmt_clean.csv")
    clean.to_csv(outpath, index=False)
    print(f"  Saved to {outpath}")

    print("\n4. Reliability analysis...")
    alpha_df = reliability_analysis(clean)

    print("\n5. Descriptive statistics...")
    desc = descriptive_statistics(clean)

    print("\n6. Construct correlations...")
    corr = correlation_matrix(clean)

    print("\n" + "=" * 60)
    print("DATA PREPARATION COMPLETE")
    print("=" * 60)
