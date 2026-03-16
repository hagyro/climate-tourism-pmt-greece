"""
Macro-level analysis of tourism flows and climate events in Greece.

Uses verified Eurostat API data to:
1. Plot tourism arrival trends for Greece (2018-2024)
2. Compare Greece vs Mediterranean competitors
3. Analyze domestic vs foreign tourist patterns
4. Identify 2023 wildfire season impact (if any)
"""

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output", "figures")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Set publication-quality defaults
plt.rcParams.update({
    "figure.figsize": (10, 6),
    "font.size": 11,
    "font.family": "serif",
    "axes.labelsize": 12,
    "axes.titlesize": 13,
    "legend.fontsize": 10,
    "figure.dpi": 150,
    "savefig.dpi": 300,
})


def load_and_prepare_arrivals():
    """Load Greece arrivals and parse time column."""
    df = pd.read_csv(os.path.join(DATA_DIR, "eurostat_arrivals_greece.csv"))
    df["date"] = pd.to_datetime(df["time"] + "-01")
    df = df.sort_values("date").reset_index(drop=True)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    return df


def load_competitor_arrivals():
    """Load Mediterranean competitor arrivals."""
    df = pd.read_csv(os.path.join(DATA_DIR, "eurostat_arrivals_mediterranean.csv"))
    df["date"] = pd.to_datetime(df["time"] + "-01")
    df = df.sort_values(["geo", "date"]).reset_index(drop=True)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    return df


def load_nights_dom_for():
    """Load domestic vs foreign nights."""
    df = pd.read_csv(os.path.join(DATA_DIR, "eurostat_nights_dom_for_greece.csv"))
    df["date"] = pd.to_datetime(df["time"] + "-01")
    df = df.sort_values(["c_resid", "date"]).reset_index(drop=True)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    return df


# === ANALYSIS 1: Greece Arrivals Time Series ===

def plot_greece_arrivals(df):
    """Plot monthly arrivals with 2023 wildfire period highlighted."""
    fig, ax = plt.subplots(figsize=(12, 6))

    ax.plot(df["date"], df["value"] / 1e6, color="#1a5276", linewidth=1.5, marker="o",
            markersize=3, label="Monthly arrivals")

    # Highlight 2023 Jul-Aug wildfire period
    wildfire_start = pd.Timestamp("2023-07-01")
    wildfire_end = pd.Timestamp("2023-09-01")
    ax.axvspan(wildfire_start, wildfire_end, alpha=0.15, color="red",
               label="2023 wildfire season (Jul-Aug)")

    # Also mark COVID period
    covid_start = pd.Timestamp("2020-03-01")
    covid_end = pd.Timestamp("2021-06-01")
    ax.axvspan(covid_start, covid_end, alpha=0.1, color="gray",
               label="COVID-19 period")

    ax.set_xlabel("Date")
    ax.set_ylabel("Tourist arrivals (millions)")
    ax.set_title("Monthly Tourist Arrivals to Greece, 2018-2024\n(Source: Eurostat, tour_occ_arm)")
    ax.legend(loc="upper left")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.grid(axis="y", alpha=0.3)
    ax.set_xlim(df["date"].min(), df["date"].max())

    plt.savefig(os.path.join(OUTPUT_DIR, "fig1_greece_arrivals_timeseries.png"))
    plt.close()
    print("  Saved fig1_greece_arrivals_timeseries.png")


# === ANALYSIS 2: Year-over-Year Comparison ===

def plot_yoy_comparison(df):
    """Compare monthly profiles across years to identify 2023 anomalies."""
    fig, ax = plt.subplots(figsize=(10, 6))

    colors = {
        2018: "#aab7b8", 2019: "#85929e",
        2022: "#5dade2", 2023: "#e74c3c", 2024: "#27ae60",
    }

    for year in [2018, 2019, 2022, 2023, 2024]:
        yr_data = df[df["year"] == year]
        lw = 2.5 if year in [2023, 2024] else 1.2
        ls = "-" if year >= 2022 else "--"
        ax.plot(yr_data["month"], yr_data["value"] / 1e6,
                color=colors[year], linewidth=lw, linestyle=ls,
                marker="o", markersize=4, label=str(year))

    ax.set_xlabel("Month")
    ax.set_ylabel("Tourist arrivals (millions)")
    ax.set_title("Monthly Arrival Profiles by Year — Greece\n(Excluding COVID years 2020-2021)")
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                         "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.legend()
    ax.grid(axis="y", alpha=0.3)

    plt.savefig(os.path.join(OUTPUT_DIR, "fig2_yoy_monthly_profile.png"))
    plt.close()
    print("  Saved fig2_yoy_monthly_profile.png")


# === ANALYSIS 3: Summer Growth Rates ===

def analyze_summer_growth(df):
    """Calculate year-over-year growth rates for summer months."""
    summer = df[df["month"].isin([6, 7, 8, 9])].copy()
    annual_summer = summer.groupby("year")["value"].sum().reset_index()
    annual_summer.columns = ["year", "summer_arrivals"]
    annual_summer["yoy_growth"] = annual_summer["summer_arrivals"].pct_change() * 100

    print("\n  Summer (Jun-Sep) Arrivals and Growth:")
    print("  " + "=" * 50)
    for _, row in annual_summer.iterrows():
        growth_str = f"{row['yoy_growth']:+.1f}%" if pd.notna(row["yoy_growth"]) else "  ---"
        print(f"  {int(row['year'])}: {row['summer_arrivals']:>12,.0f}  YoY: {growth_str}")

    # Compare 2023 summer to pre-COVID 2019
    if 2019 in annual_summer["year"].values and 2023 in annual_summer["year"].values:
        s2019 = annual_summer.loc[annual_summer["year"] == 2019, "summer_arrivals"].iloc[0]
        s2023 = annual_summer.loc[annual_summer["year"] == 2023, "summer_arrivals"].iloc[0]
        print(f"\n  2023 vs 2019 (pre-COVID benchmark): {(s2023/s2019 - 1)*100:+.1f}%")

    if 2024 in annual_summer["year"].values:
        s2024 = annual_summer.loc[annual_summer["year"] == 2024, "summer_arrivals"].iloc[0]
        print(f"  2024 vs 2019 (pre-COVID benchmark): {(s2024/s2019 - 1)*100:+.1f}%")

    return annual_summer


# === ANALYSIS 4: Mediterranean Comparison ===

def plot_mediterranean_comparison(df_comp):
    """Compare Greece to competitor destinations — indexed to 2019."""
    # Annual totals
    annual = df_comp.groupby(["geo", "year"])["value"].sum().reset_index()

    # Index to 2019 = 100
    base_2019 = annual[annual["year"] == 2019].set_index("geo")["value"]
    annual["indexed"] = annual.apply(
        lambda r: (r["value"] / base_2019.get(r["geo"], np.nan)) * 100
        if r["geo"] in base_2019.index else np.nan, axis=1
    )

    country_names = {
        "EL": "Greece", "ES": "Spain", "IT": "Italy",
        "HR": "Croatia", "PT": "Portugal", "CY": "Cyprus", "MT": "Malta",
    }
    colors = {
        "EL": "#e74c3c", "ES": "#f39c12", "IT": "#27ae60",
        "HR": "#3498db", "PT": "#8e44ad", "CY": "#1abc9c", "MT": "#95a5a6",
    }

    fig, ax = plt.subplots(figsize=(10, 6))
    for geo in annual["geo"].unique():
        geo_data = annual[annual["geo"] == geo].sort_values("year")
        lw = 2.5 if geo == "EL" else 1.2
        ax.plot(geo_data["year"], geo_data["indexed"],
                color=colors.get(geo, "gray"), linewidth=lw,
                marker="o", markersize=4,
                label=country_names.get(geo, geo))

    ax.axhline(y=100, color="black", linewidth=0.5, linestyle=":")
    ax.set_xlabel("Year")
    ax.set_ylabel("Arrivals index (2019 = 100)")
    ax.set_title("Tourist Arrivals Recovery — Mediterranean Destinations\n(Indexed to 2019, Source: Eurostat)")
    ax.legend(loc="lower right")
    ax.grid(axis="y", alpha=0.3)

    plt.savefig(os.path.join(OUTPUT_DIR, "fig3_mediterranean_comparison.png"))
    plt.close()
    print("  Saved fig3_mediterranean_comparison.png")

    # Print the indexed values
    print("\n  Arrivals Index (2019=100):")
    pivot = annual.pivot(index="year", columns="geo", values="indexed").round(1)
    pivot.columns = [country_names.get(c, c) for c in pivot.columns]
    print(pivot.to_string())


# === ANALYSIS 5: Domestic vs Foreign ===

def plot_domestic_foreign(df_nights):
    """Analyze domestic vs foreign tourist nights."""
    dom = df_nights[df_nights["c_resid"] == "DOM"].copy()
    foreign = df_nights[df_nights["c_resid"] == "FOR"].copy()

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Left: time series
    ax = axes[0]
    ax.plot(dom["date"], dom["value"] / 1e6, color="#2980b9", linewidth=1.5, label="Domestic")
    ax.plot(foreign["date"], foreign["value"] / 1e6, color="#e74c3c", linewidth=1.5, label="Foreign")
    ax.set_title("Tourist Nights in Greece\nDomestic vs Foreign")
    ax.set_ylabel("Nights (millions)")
    ax.legend()
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.grid(axis="y", alpha=0.3)

    # Right: domestic share over time (annual)
    ax = axes[1]
    total = df_nights[df_nights["c_resid"] == "TOTAL"].copy()

    # Merge domestic and total by date
    merged = dom[["date", "year", "month", "value"]].merge(
        total[["date", "value"]], on="date", suffixes=("_dom", "_total")
    )
    merged["dom_share"] = merged["value_dom"] / merged["value_total"] * 100

    # Annual average share
    annual_share = merged.groupby("year")["dom_share"].mean()
    ax.bar(annual_share.index, annual_share.values, color="#2980b9", alpha=0.7)
    ax.set_title("Domestic Tourism Share\n(% of total nights)")
    ax.set_ylabel("Domestic share (%)")
    ax.set_ylim(0, 50)
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "fig4_domestic_foreign.png"))
    plt.close()
    print("  Saved fig4_domestic_foreign.png")

    # Print annual shares
    print("\n  Domestic Tourism Share (% of total nights):")
    for year, share in annual_share.items():
        print(f"  {year}: {share:.1f}%")


# === ANALYSIS 6: July-August Focus (Wildfire months) ===

def analyze_wildfire_months(df):
    """Detailed analysis of July-August arrivals — the wildfire months."""
    jul_aug = df[df["month"].isin([7, 8])].copy()
    annual_jul_aug = jul_aug.groupby("year")["value"].sum().reset_index()
    annual_jul_aug.columns = ["year", "jul_aug_arrivals"]
    annual_jul_aug["yoy_growth"] = annual_jul_aug["jul_aug_arrivals"].pct_change() * 100

    print("\n  July-August Arrivals (Peak Wildfire Months):")
    print("  " + "=" * 55)
    for _, row in annual_jul_aug.iterrows():
        growth_str = f"{row['yoy_growth']:+.1f}%" if pd.notna(row["yoy_growth"]) else "  ---"
        print(f"  {int(row['year'])}: {row['jul_aug_arrivals']:>12,.0f}  YoY: {growth_str}")

    # Key comparison: 2023 Jul-Aug vs 2022 Jul-Aug
    if 2022 in annual_jul_aug["year"].values and 2023 in annual_jul_aug["year"].values:
        ja2022 = annual_jul_aug.loc[annual_jul_aug["year"] == 2022, "jul_aug_arrivals"].iloc[0]
        ja2023 = annual_jul_aug.loc[annual_jul_aug["year"] == 2023, "jul_aug_arrivals"].iloc[0]
        ja2019 = annual_jul_aug.loc[annual_jul_aug["year"] == 2019, "jul_aug_arrivals"].iloc[0]
        print(f"\n  Key findings:")
        print(f"  2023 Jul-Aug vs 2022: {(ja2023/ja2022-1)*100:+.1f}%")
        print(f"  2023 Jul-Aug vs 2019: {(ja2023/ja2019-1)*100:+.1f}%")

    return annual_jul_aug


if __name__ == "__main__":
    print("=" * 60)
    print("MACRO ANALYSIS: TOURISM & CLIMATE IN GREECE")
    print("=" * 60)

    # Load data
    print("\nLoading data...")
    df_arr = load_and_prepare_arrivals()
    print(f"  Arrivals: {len(df_arr)} months, {df_arr['date'].min()} to {df_arr['date'].max()}")

    df_comp = load_competitor_arrivals()
    print(f"  Competitors: {len(df_comp)} rows, countries: {df_comp['geo'].unique()}")

    df_nights = load_nights_dom_for()
    print(f"  Nights: {len(df_nights)} rows")

    # Run analyses
    print("\n--- FIGURE 1: Time Series ---")
    plot_greece_arrivals(df_arr)

    print("\n--- FIGURE 2: Year-over-Year Profiles ---")
    plot_yoy_comparison(df_arr)

    print("\n--- ANALYSIS: Summer Growth Rates ---")
    analyze_summer_growth(df_arr)

    print("\n--- ANALYSIS: July-August (Wildfire Months) ---")
    analyze_wildfire_months(df_arr)

    print("\n--- FIGURE 3: Mediterranean Comparison ---")
    plot_mediterranean_comparison(df_comp)

    print("\n--- FIGURE 4: Domestic vs Foreign ---")
    plot_domestic_foreign(df_nights)

    print("\n" + "=" * 60)
    print("MACRO ANALYSIS COMPLETE")
    print("=" * 60)
