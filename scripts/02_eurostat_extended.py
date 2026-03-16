"""
Extended Eurostat data acquisition:
- Arrivals for competitor Mediterranean destinations (one by one)
- Nights by residence (domestic vs foreign) for Greece
- Breakdown by key origin markets
"""

import requests
import pandas as pd
import os
import time

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
BASE_URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"


def fetch_eurostat_json(dataset_id: str, params: dict) -> dict:
    url = f"{BASE_URL}/{dataset_id}"
    resp = requests.get(url, params=params, timeout=120)
    if resp.status_code != 200:
        print(f"  FAILED ({resp.status_code}): {resp.text[:200]}")
        return None
    return resp.json()


def eurostat_json_to_df(data: dict) -> pd.DataFrame:
    if data is None:
        return pd.DataFrame()
    dimensions = data["dimension"]
    dim_ids = list(data["id"])
    dim_labels = {}
    dim_sizes = []
    for dim_id in dim_ids:
        dim_info = dimensions[dim_id]
        cat = dim_info["category"]
        idx = cat["index"]
        labels = cat.get("label", {})
        if isinstance(idx, dict):
            pos_to_code = {v: k for k, v in idx.items()}
        else:
            pos_to_code = {i: v for i, v in enumerate(idx)}
        pos_to_label = {pos: labels.get(code, code) for pos, code in pos_to_code.items()}
        dim_labels[dim_id] = (pos_to_code, pos_to_label)
        dim_sizes.append(len(pos_to_code))
    values = data["value"]
    records = []
    for flat_idx_str, val in values.items():
        flat_idx = int(flat_idx_str)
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
        record["value"] = val
        records.append(record)
    return pd.DataFrame(records)


# --- 1. Competitor arrivals (one country at a time) ---

def fetch_competitor_arrivals():
    """Fetch arrivals for each Mediterranean competitor separately."""
    countries = {
        "EL": "Greece",
        "ES": "Spain",
        "IT": "Italy",
        "HR": "Croatia",
        "PT": "Portugal",
        "CY": "Cyprus",
        "MT": "Malta",
    }
    all_dfs = []
    for code, name in countries.items():
        print(f"  Fetching arrivals for {name} ({code})...")
        params = {
            "geo": code,
            "freq": "M",
            "c_resid": "TOTAL",
            "unit": "NR",
            "nace_r2": "I551-I553",
            "sinceTimePeriod": "2018-01",
            "untilTimePeriod": "2024-12",
        }
        data = fetch_eurostat_json("tour_occ_arm", params)
        df = eurostat_json_to_df(data)
        if len(df) > 0:
            df["country_name"] = name
            all_dfs.append(df)
            print(f"    Got {len(df)} rows")
        else:
            print(f"    No data")
        time.sleep(0.5)  # Rate limiting

    if all_dfs:
        combined = pd.concat(all_dfs, ignore_index=True)
        outpath = os.path.join(OUTPUT_DIR, "eurostat_arrivals_mediterranean.csv")
        combined.to_csv(outpath, index=False)
        print(f"  Total: {len(combined)} rows saved")
        return combined
    return None


# --- 2. Nights by residence type (domestic/foreign) ---

def fetch_nights_by_residence():
    """Fetch nights for Greece split by domestic vs foreign tourists."""
    residences = {
        "TOTAL": "Total",
        "DOM": "Domestic",
        "FOR": "Foreign",
    }
    all_dfs = []
    for code, name in residences.items():
        print(f"  Fetching nights for {name} ({code})...")
        params = {
            "geo": "EL",
            "freq": "M",
            "c_resid": code,
            "unit": "NR",
            "nace_r2": "I551-I553",
            "sinceTimePeriod": "2018-01",
            "untilTimePeriod": "2024-12",
        }
        data = fetch_eurostat_json("tour_occ_nim", params)
        df = eurostat_json_to_df(data)
        if len(df) > 0:
            df["residence_name"] = name
            all_dfs.append(df)
            print(f"    Got {len(df)} rows")
        time.sleep(0.5)

    if all_dfs:
        combined = pd.concat(all_dfs, ignore_index=True)
        outpath = os.path.join(OUTPUT_DIR, "eurostat_nights_dom_for_greece.csv")
        combined.to_csv(outpath, index=False)
        print(f"  Total: {len(combined)} rows saved")
        return combined
    return None


# --- 3. Arrivals by residence for Greece (key origin markets) ---

def fetch_arrivals_by_origin():
    """Fetch arrivals to Greece by key origin countries."""
    origins = {
        "TOTAL": "Total",
        "DOM": "Domestic",
        "FOR": "Foreign",
        "DE": "Germany",
        "GB": "United Kingdom",
        "FR": "France",
        "IT": "Italy",
        "NL": "Netherlands",
    }
    all_dfs = []
    for code, name in origins.items():
        print(f"  Fetching arrivals from {name} ({code})...")
        params = {
            "geo": "EL",
            "freq": "M",
            "c_resid": code,
            "unit": "NR",
            "nace_r2": "I551-I553",
            "sinceTimePeriod": "2018-01",
            "untilTimePeriod": "2024-12",
        }
        data = fetch_eurostat_json("tour_occ_arm", params)
        df = eurostat_json_to_df(data)
        if len(df) > 0:
            df["origin_name"] = name
            all_dfs.append(df)
            print(f"    Got {len(df)} rows")
        time.sleep(0.5)

    if all_dfs:
        combined = pd.concat(all_dfs, ignore_index=True)
        outpath = os.path.join(OUTPUT_DIR, "eurostat_arrivals_by_origin.csv")
        combined.to_csv(outpath, index=False)
        print(f"  Total: {len(combined)} rows saved")
        return combined
    return None


if __name__ == "__main__":
    print("=" * 60)
    print("EXTENDED EUROSTAT DATA ACQUISITION")
    print("=" * 60)

    print("\n1. Mediterranean competitor arrivals")
    df_comp = fetch_competitor_arrivals()

    print("\n2. Greece nights — domestic vs foreign")
    df_dom = fetch_nights_by_residence()

    print("\n3. Greece arrivals — by origin country")
    df_orig = fetch_arrivals_by_origin()

    print("\n" + "=" * 60)
    print("COMPLETE")
    print("=" * 60)
