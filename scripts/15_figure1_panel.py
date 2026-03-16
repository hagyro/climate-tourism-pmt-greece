"""
Figure 1: Panel plot (two aligned subplots) replacing dual-axis chart.
Addresses Minor #12: dual-axis charts can mislead by implying correlation.
"""

import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output", "figures")
os.makedirs(OUTPUT_DIR, exist_ok=True)

plt.rcParams.update({
    "font.size": 10,
    "font.family": "serif",
    "figure.dpi": 150,
    "savefig.dpi": 300,
})


def create_panel_figure():
    # Load arrivals
    df_arr = pd.read_csv(os.path.join(DATA_DIR, "eurostat_arrivals_greece.csv"))
    df_arr["date"] = pd.to_datetime(df_arr["time"] + "-01")
    df_arr["year"] = df_arr["date"].dt.year
    df_arr["month"] = df_arr["date"].dt.month

    summer = df_arr[df_arr["month"].isin([6, 7, 8, 9])]
    annual_summer = summer.groupby("year")["value"].sum().reset_index()
    annual_summer.columns = ["year", "summer_arrivals"]

    fires = pd.DataFrame({
        "year": [2018, 2019, 2020, 2021, 2022, 2023],
        "burned_area_ha": [15464, 9153, 9300, 108418, 18807, 136499],
    })

    merged = annual_summer.merge(fires, on="year", how="inner")

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 7), sharex=True,
                                     gridspec_kw={"hspace": 0.08})

    x = np.arange(len(merged))
    years = merged["year"].astype(int).values

    # Panel A: Summer arrivals
    colors_arr = []
    for yr in years:
        if yr in [2020, 2021]:
            colors_arr.append("#bdc3c7")
        elif yr == 2023:
            colors_arr.append("#2980b9")
        else:
            colors_arr.append("#2980b9")

    ax1.bar(x, merged["summer_arrivals"] / 1e6, 0.6, color=colors_arr, alpha=0.85,
            edgecolor="white", linewidth=0.5)
    ax1.set_ylabel("Summer arrivals (millions)")
    ax1.set_ylim(0, 28)
    ax1.text(0.02, 0.95, "(a) Tourist arrivals (June\u2013September)",
             transform=ax1.transAxes, fontsize=10, fontweight="bold", va="top")

    for i, (_, row) in enumerate(merged.iterrows()):
        ax1.text(i, row["summer_arrivals"] / 1e6 + 0.4,
                 f'{row["summer_arrivals"]/1e6:.1f}',
                 ha="center", fontsize=8, color="#2c3e50")

    # COVID annotation
    ax1.annotate("COVID-19", xy=(2, merged.iloc[2]["summer_arrivals"] / 1e6),
                 xytext=(1.3, 14), arrowprops=dict(arrowstyle="->", color="gray"),
                 fontsize=8, color="gray", ha="center")

    # Panel B: Burned area
    colors_fire = []
    for yr in years:
        if yr in [2021, 2023]:
            colors_fire.append("#e74c3c")
        else:
            colors_fire.append("#d35400")

    ax2.bar(x, merged["burned_area_ha"] / 1000, 0.6, color=colors_fire, alpha=0.85,
            edgecolor="white", linewidth=0.5)
    ax2.set_ylabel("Burned area (thousand ha)")
    ax2.set_ylim(0, 180)
    ax2.set_xticks(x)
    ax2.set_xticklabels(years)
    ax2.set_xlabel("Year")
    ax2.text(0.02, 0.95, "(b) Wildfire burned area",
             transform=ax2.transAxes, fontsize=10, fontweight="bold", va="top")

    for i, (_, row) in enumerate(merged.iterrows()):
        ax2.text(i, row["burned_area_ha"] / 1000 + 3,
                 f'{row["burned_area_ha"]/1000:.0f}k',
                 ha="center", fontsize=8, color="#8b0000")

    # Source note
    fig.text(0.5, 0.01,
             "Sources: Eurostat (tour_occ_arm), EFFIS/JRC (report_2023.xlsx).",
             ha="center", fontsize=8, color="gray")

    plt.savefig(os.path.join(OUTPUT_DIR, "fig1_arrivals_fires.png"), bbox_inches="tight")
    plt.savefig(os.path.join(OUTPUT_DIR, "fig1_arrivals_fires.pdf"), bbox_inches="tight")
    plt.close()
    print("Saved fig1_arrivals_fires.png and .pdf")


if __name__ == "__main__":
    create_panel_figure()
