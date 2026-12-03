from pathlib import Path

import pandas as pd
import requests


BLS_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
CSV_PATH = Path(__file__).resolve().parents[1] / "data" / "labor_market.csv"

# Each series uses the same label and unit as the original Colab export.
INDICATORS = {
    "CES0000000001": ("Total nonfarm payroll employment", "Thousands of jobs"),
    "LNS14000000": ("Unemployment rate", "Percent"),
    "LNS11300000": ("Labor force participation rate", "Percent"),
    "LNS12300000": ("Employment-population ratio", "Percent"),
    "CES0500000003": ("Average hourly earnings, private sector", "Dollars per hour"),
    "CES0500000002": ("Average weekly hours, private sector", "Hours per week"),
}


def collect_data():
    response = requests.post(
        BLS_URL,
        json={"seriesid": list(INDICATORS)},
        timeout=30,
    )
    response.raise_for_status()
    result = response.json()

    if result["status"] != "REQUEST_SUCCEEDED":
        raise RuntimeError(f"BLS request failed: {result.get('message')}")

    monthly_periods = {f"M{month:02d}" for month in range(1, 13)}
    records = []

    for series in result["Results"]["series"]:
        series_id = series["seriesID"]
        indicator, unit = INDICATORS[series_id]

        for observation in series["data"]:
            period = observation["period"]
            if period not in monthly_periods:
                continue

            records.append({
                "date": f"{observation['year']}-{period[1:]}-01",
                "series_id": series_id,
                "indicator": indicator,
                "value": observation["value"],
                "unit": unit,
            })

    incoming = pd.DataFrame(records)
    if incoming.empty or set(incoming["series_id"]) != set(INDICATORS):
        raise ValueError("BLS did not return monthly records for all six indicators.")

    # BLS used a dash for the three missing October 2025 observations.
    incoming["value"] = pd.to_numeric(incoming["value"].replace("-", None))
    return incoming


def update_csv():
    incoming = collect_data()
    existing = pd.read_csv(CSV_PATH) if CSV_PATH.exists() else incoming.iloc[:0]

    # Incoming rows come last, so a revised BLS value replaces the older one.
    combined = pd.concat([existing, incoming], ignore_index=True)
    combined = combined.drop_duplicates(["series_id", "date"], keep="last")
    combined = combined.sort_values(["date", "indicator"])

    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = CSV_PATH.with_suffix(".tmp")
    combined.to_csv(temporary_path, index=False, na_rep="")
    temporary_path.replace(CSV_PATH)

    print(f"Saved {len(combined)} rows through {combined['date'].max()}.")


if __name__ == "__main__":
    update_csv()
