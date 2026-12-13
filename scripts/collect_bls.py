# ECON 8320 – Tools for Data Analysis
# Project: U.S. Labor Market Statistics Dashboard
# Author: Jonathan Acheampong
#
# This script retrieves monthly labor market statistics from the
# BLS Public API, cleans the data, incorporates revisions and
# updates the CSV file used by the Streamlit dashboard.
from pathlib import Path

import pandas as pd
import requests

# Define the BLS Public API endpoint for retrieving time-series data.
# Use a relative file path to ensure the script runs across
# different computers and GitHub Actions environments.
BLS_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
CSV_PATH = Path(__file__).resolve().parents[1] / "data" / "labor_market.csv"

# Map each BLS series ID to its indicator name and measurement unit.
# These six indicators provide an overview of the U.S. labor market.
INDICATORS = {
    "CES0000000001": ("Total nonfarm payroll employment", "Thousands of jobs"),
    "LNS14000000": ("Unemployment rate", "Percent"),
    "LNS11300000": ("Labor force participation rate", "Percent"),
    "LNS12300000": ("Employment-population ratio", "Percent"),
    "CES0500000003": ("Average hourly earnings, private sector", "Dollars per hour"),
    "CES0500000002": ("Average weekly hours, private sector", "Hours per week"),
}

# Retrieve and standardize monthly observations for all six
# labor market indicators using the BLS Public API.
def collect_data():
# Request all six indicators in a single API call and limit the waiting time to 30 seconds.
    response = requests.post(
        BLS_URL,
        json={"seriesid": list(INDICATORS)},
        timeout=30,
    )
# Check for HTTP errors before processing the API response.
    response.raise_for_status()
    result = response.json()
# Verify that the BLS successfully processed the request.
    if result["status"] != "REQUEST_SUCCEEDED":
        raise RuntimeError(f"BLS request failed: {result.get('message')}")
# Restrict observations to monthly periods (M01–M12) and exclude annual averages.
    monthly_periods = {f"M{month:02d}" for month in range(1, 13)}
    records = []
# Loop through each economic series and retrieve its corresponding indicator name and measurement unit.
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
    # Convert the collected records into a pandas DataFrame.
    incoming = pd.DataFrame(records)
    # Confirm that all six indicators contain monthly observations
    # before updating the existing dataset.
    if incoming.empty or set(incoming["series_id"]) != set(INDICATORS):
        raise ValueError("BLS did not return monthly records for all six indicators.")

    # BLS used a dash for the three missing October 2025 observations.
    incoming["value"] = pd.to_numeric(incoming["value"].replace("-", None))
    return incoming

# Update the historical dataset with newly released observations
# and incorporate revisions to previously published BLS figures.
def update_csv():
    incoming = collect_data()
    # Load the historical dataset or initialize an empty
    # dataset if the script is running for the first time.
    existing = pd.read_csv(CSV_PATH) if CSV_PATH.exists() else incoming.iloc[:0]

    # Combine historical records with newly retrieved observations.
    combined = pd.concat([existing, incoming], ignore_index=True)
    # Use series ID and date as a unique identifier.
    # Keep the latest observation to incorporate BLS revisions
    # and prevent duplicate records during repeated executions.
    combined = combined.drop_duplicates(["series_id", "date"], keep="last")
    # Sort observations chronologically and alphabetically
    # to maintain a consistent dataset structure.
    combined = combined.sort_values(["date", "indicator"])

    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Save the updated dataset to a temporary file first
    # to protect the original CSV if the writing process fails.
    temporary_path = CSV_PATH.with_suffix(".tmp")
    combined.to_csv(temporary_path, index=False, na_rep="")
    temporary_path.replace(CSV_PATH)
    # Report the total number of records and latest reporting
    # month for monitoring through GitHub Actions logs.
    print(f"Saved {len(combined)} rows through {combined['date'].max()}.")

# Execute the data collection pipeline only when the script
# is run directly, allowing other scripts to import its functions
# without triggering unnecessary API requests.
if __name__ == "__main__":
    update_csv()
