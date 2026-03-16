"""
Acquire Eurostat tourism data for Greece.

Datasets:
1. tour_occ_nim — Nights spent at tourist accommodation establishments (monthly)
2. tour_occ_arm — Arrivals at tourist accommodation establishments (monthly)

Eurostat SDMX REST API v2.1
"""

import requests
import pandas as pd
import json
import os
from io import StringIO

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
os.makedirs(OUTPUT_DIR, exist_ok=True)

BASE_URL = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data"

# --- Helper functions ---

def fetch_eurostat_json(dataset_id: str, params: dict) -> dict:
    """Fetch data from Eurostat JSON API."""
    url = f"https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{dataset_id}"
    print(f"Fetching {dataset_id} from Eurostat...")
    print(f"  URL: {url}")
    print(f"  Params: {params}")
    resp = requests.get(url, params=params, timeout=120)
    print(f"  Status: {resp.status_code}")
    if resp.status_code != 200:
        print(f"  Response: {resp.text[:500]}")
        raise RuntimeError(f"Eurostat API returned {resp.status_code}")
    return resp.json()


def eurostat_json_to_df(data: dict) -> pd.DataFrame:
    """Convert Eurostat JSON-stat format to pandas DataFrame."""
    dimensions = data["dimension"]
    dim_ids = list(data["id"])

    # Build dimension label lookups
    dim_labels = {}
    dim_sizes = []
    for dim_id in dim_ids:
        dim_info = dimensions[dim_id]
        cat = dim_info["category"]
        idx = cat["index"]
        labels = cat.get("label", {})
        # Build position -> label mapping
        if isinstance(idx, dict):
            pos_to_code = {v: k for k, v in idx.items()}
        else:
            pos_to_code = {i: v for i, v in enumerate(idx)}
        pos_to_label = {pos: labels.get(code, code) for pos, code in pos_to_code.items()}
        dim_labels[dim_id] = (pos_to_code, pos_to_label)
        dim_sizes.append(len(pos_to_code))

    # Parse values
    values = data["value"]

    records = []
    for flat_idx_str, val in values.items():
        flat_idx = int(flat_idx_str)
        # Unflatten index
        coords = []
        remainder = flat_idx
        for size in reversed(dim_sizes):
            coords.append(remainder % size)
            remainder //= size
        coords.reverse()

        record = {}
        for i, dim_id in enumerate(dim_ids):
            pos = coords[i]
            pos_to_code, pos_to_label = dim_labels[dim_id]
            record[dim_id] = pos_to_code.get(pos, str(pos))
            record[f"{dim_id}_label"] = pos_to_label.get(pos, str(pos))
        record["value"] = val
        records.append(record)

    return pd.DataFrame(records)


# --- Data acquisition ---

def fetch_arrivals_greece():
    """
    Fetch monthly tourist arrivals to Greece.
    Dataset: tour_occ_arm (arrivals at tourist accommodation)
    Filter: Greece (EL), monthly, total + by partner country, 2018-2024
    """
    params = {
        "geo": "EL",
        "freq": "M",
        "c_resid": "TOTAL",  # Total + by residence
        "unit": "NR",
        "nace_r2": "I551-I553",  # Hotels and similar
        "sinceTimePeriod": "2018-01",
        "untilTimePeriod": "2024-12",
    }

    try:
        data = fetch_eurostat_json("tour_occ_arm", params)
        df = eurostat_json_to_df(data)
        outpath = os.path.join(OUTPUT_DIR, "eurostat_arrivals_greece.csv")
        df.to_csv(outpath, index=False)
        print(f"  Saved {len(df)} rows to {outpath}")
        return df
    except Exception as e:
        print(f"  Error fetching arrivals: {e}")
        return None


def fetch_nights_greece():
    """
    Fetch monthly nights spent at tourist accommodation in Greece.
    Dataset: tour_occ_nim
    """
    params = {
        "geo": "EL",
        "freq": "M",
        "c_resid": "TOTAL",
        "unit": "NR",
        "nace_r2": "I551-I553",
        "sinceTimePeriod": "2018-01",
        "untilTimePeriod": "2024-12",
    }

    try:
        data = fetch_eurostat_json("tour_occ_nim", params)
        df = eurostat_json_to_df(data)
        outpath = os.path.join(OUTPUT_DIR, "eurostat_nights_greece.csv")
        df.to_csv(outpath, index=False)
        print(f"  Saved {len(df)} rows to {outpath}")
        return df
    except Exception as e:
        print(f"  Error fetching nights: {e}")
        return None


def fetch_arrivals_competitors():
    """
    Fetch monthly arrivals for competitor Mediterranean destinations.
    Countries: Spain (ES), Italy (IT), Croatia (HR), Turkey (TR), Portugal (PT)
    For DiD / comparative analysis.
    """
    competitors = ["ES", "IT", "HR", "TR", "PT", "EL"]

    params = {
        "geo": ",".join(competitors),
        "freq": "M",
        "c_resid": "TOTAL",
        "unit": "NR",
        "nace_r2": "I551-I553",
        "sinceTimePeriod": "2018-01",
        "untilTimePeriod": "2024-12",
    }

    try:
        data = fetch_eurostat_json("tour_occ_arm", params)
        df = eurostat_json_to_df(data)
        outpath = os.path.join(OUTPUT_DIR, "eurostat_arrivals_mediterranean.csv")
        df.to_csv(outpath, index=False)
        print(f"  Saved {len(df)} rows to {outpath}")
        return df
    except Exception as e:
        print(f"  Error fetching competitor arrivals: {e}")
        return None


def fetch_nights_by_origin():
    """
    Fetch nights spent in Greece by country of residence of tourist.
    This shows which origin markets are most affected.
    """
    params = {
        "geo": "EL",
        "freq": "M",
        "c_resid": "DOM,FOR,DE,GB,FR,IT,NL,US",  # Domestic, Foreign, key markets
        "unit": "NR",
        "nace_r2": "I551-I553",
        "sinceTimePeriod": "2018-01",
        "untilTimePeriod": "2024-12",
    }

    try:
        data = fetch_eurostat_json("tour_occ_nim", params)
        df = eurostat_json_to_df(data)
        outpath = os.path.join(OUTPUT_DIR, "eurostat_nights_by_origin.csv")
        df.to_csv(outpath, index=False)
        print(f"  Saved {len(df)} rows to {outpath}")
        return df
    except Exception as e:
        print(f"  Error fetching nights by origin: {e}")
        return None


if __name__ == "__main__":
    print("=" * 60)
    print("EUROSTAT TOURISM DATA ACQUISITION")
    print("=" * 60)

    print("\n1. Monthly arrivals — Greece")
    df_arr = fetch_arrivals_greece()

    print("\n2. Monthly nights — Greece")
    df_nights = fetch_nights_greece()

    print("\n3. Monthly arrivals — Mediterranean competitors")
    df_comp = fetch_arrivals_competitors()

    print("\n4. Nights by tourist origin — Greece")
    df_origin = fetch_nights_by_origin()

    print("\n" + "=" * 60)
    print("DATA ACQUISITION COMPLETE")
    print("=" * 60)

    # Quick summary of what we got
    for name, df in [("Arrivals GR", df_arr), ("Nights GR", df_nights),
                     ("Arrivals Med", df_comp), ("Nights by origin", df_origin)]:
        if df is not None:
            print(f"  {name}: {len(df)} rows, columns: {list(df.columns)}")
        else:
            print(f"  {name}: FAILED")
