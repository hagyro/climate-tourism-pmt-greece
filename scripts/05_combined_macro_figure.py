"""
Combined macro figure: Tourism arrivals + wildfire burned area.
Shows the resilience paradox — record wildfires in 2023 coincided with record tourism.
All data verified from official sources (Eurostat API, EFFIS/JRC Excel report).
"""

import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output", "figures")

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


def create_combined_figure():
    """
    Dual-axis figure: annual summer arrivals (bar) + burned area (line).
    This is the key Figure 1 for the paper.
    """
    # Load arrivals
    df_arr = pd.read_csv(os.path.join(DATA_DIR, "eurostat_arrivals_greece.csv"))
    df_arr["date"] = pd.to_datetime(df_arr["time"] + "-01")
    df_arr["year"] = df_arr["date"].dt.year
    df_arr["month"] = df_arr["date"].dt.month

    # Summer arrivals (Jun-Sep)
    summer = df_arr[df_arr["month"].isin([6, 7, 8, 9])]
    annual_summer = summer.groupby("year")["value"].sum().reset_index()
    annual_summer.columns = ["year", "summer_arrivals"]

    # Fire data (verified from EFFIS/JRC report_2023.xlsx)
    fires = pd.DataFrame({
        "year": [2018, 2019, 2020, 2021, 2022, 2023],
        "burned_area_ha": [15464, 9153, 9300, 108418, 18807, 136499],
    })

    # Merge
    merged = annual_summer.merge(fires, on="year", how="inner")

    # Create figure
    fig, ax1 = plt.subplots(figsize=(10, 6))

    # Bars: summer arrivals
    x = np.arange(len(merged))
    colors = ["#2980b9"] * len(merged)
    # Highlight 2023
    for i, yr in enumerate(merged["year"]):
        if yr == 2023:
            colors[i] = "#e74c3c"
        elif yr in [2020, 2021]:
            colors[i] = "#bdc3c7"

    bars = ax1.bar(x, merged["summer_arrivals"] / 1e6, 0.6,
                   color=colors, alpha=0.8, label="Summer arrivals (Jun-Sep)")
    ax1.set_xlabel("Year")
    ax1.set_ylabel("Summer tourist arrivals (millions)", color="#2980b9")
    ax1.tick_params(axis="y", labelcolor="#2980b9")
    ax1.set_xticks(x)
    ax1.set_xticklabels(merged["year"].astype(int))
    ax1.set_ylim(0, 28)

    # Line: burned area (right axis)
    ax2 = ax1.twinx()
    ax2.plot(x, merged["burned_area_ha"] / 1000, "D-",
             color="#d35400", linewidth=2, markersize=8, label="Burned area")
    ax2.set_ylabel("Burned area (thousand hectares)", color="#d35400")
    ax2.tick_params(axis="y", labelcolor="#d35400")
    ax2.set_ylim(0, 180)

    # Add value labels on bars
    for i, (_, row) in enumerate(merged.iterrows()):
        ax1.text(i, row["summer_arrivals"] / 1e6 + 0.3,
                 f'{row["summer_arrivals"]/1e6:.1f}M',
                 ha="center", fontsize=9, color="#2c3e50")

    # Add burned area labels
    for i, (_, row) in enumerate(merged.iterrows()):
        offset = 5 if row["burned_area_ha"] < 50000 else -10
        ax2.text(i + 0.1, row["burned_area_ha"] / 1000 + offset,
                 f'{row["burned_area_ha"]/1000:.0f}k ha',
                 ha="center", fontsize=8, color="#d35400", style="italic")

    # Annotations
    ax1.annotate("COVID-19\nimpact",
                 xy=(2, merged.iloc[2]["summer_arrivals"] / 1e6),
                 xytext=(1.5, 15),
                 arrowprops=dict(arrowstyle="->", color="gray"),
                 fontsize=9, color="gray", ha="center")

    ax1.annotate("Record wildfires\n+ Record tourism",
                 xy=(5, merged.iloc[5]["summer_arrivals"] / 1e6),
                 xytext=(4.2, 26),
                 arrowprops=dict(arrowstyle="->", color="#e74c3c"),
                 fontsize=9, color="#e74c3c", ha="center", fontweight="bold")

    # Combined legend
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left")

    ax1.set_title("The Tourism Resilience Paradox: Greece 2018-2023\n"
                  "Sources: Eurostat (tour_occ_arm), EFFIS/JRC (report_2023.xlsx)")

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "fig_combined_arrivals_fires.png"), bbox_inches="tight")
    plt.close()
    print("Saved fig_combined_arrivals_fires.png")


def create_mediterranean_indexed_table():
    """Create a clean table of Mediterranean arrivals indexed to 2019."""
    df = pd.read_csv(os.path.join(DATA_DIR, "eurostat_arrivals_mediterranean.csv"))
    df["date"] = pd.to_datetime(df["time"] + "-01")
    df["year"] = df["date"].dt.year

    annual = df.groupby(["geo", "year"])["value"].sum().reset_index()

    # Index to 2019
    base = annual[annual["year"] == 2019].set_index("geo")["value"]
    annual["index_2019"] = annual.apply(
        lambda r: round(r["value"] / base.get(r["geo"], 1) * 100, 1), axis=1
    )

    pivot = annual.pivot(index="year", columns="geo", values="index_2019")
    names = {"EL": "Greece", "ES": "Spain", "IT": "Italy", "HR": "Croatia",
             "PT": "Portugal", "CY": "Cyprus", "MT": "Malta"}
    pivot.columns = [names.get(c, c) for c in pivot.columns]

    # Reorder: Greece first
    cols = ["Greece"] + [c for c in pivot.columns if c != "Greece"]
    pivot = pivot[cols]

    outpath = os.path.join(os.path.dirname(__file__), "..", "output", "tables")
    os.makedirs(outpath, exist_ok=True)
    pivot.to_csv(os.path.join(outpath, "table_mediterranean_index.csv"))
    print("\nMediterranean Arrivals Index (2019=100):")
    print(pivot.to_string())
    print(f"\nSaved to output/tables/table_mediterranean_index.csv")


if __name__ == "__main__":
    print("=" * 60)
    print("COMBINED MACRO FIGURES & TABLES")
    print("=" * 60)

    create_combined_figure()
    create_mediterranean_indexed_table()

    print("\n" + "=" * 60)
    print("COMPLETE")
    print("=" * 60)
