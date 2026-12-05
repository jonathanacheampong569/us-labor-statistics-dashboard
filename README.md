# US-labor-statistics-dashboard
An interactive Streamlit dashboard that tracks six U.S. labor market indicators using Bureau of Labor Statistics data and GitHub Actions. Built for ECON 8320 at the University of Nebraska at Omaha

[Open the U.S. Labor Market Dashboard](https://us-labor-statistics-dashboard-hyjwrt6pmetjcyhrvtnsja.streamlit.app/)

## Run locally

This project was tested with Python 3.13. With Git and Python installed, run these commands in a terminal:

```bash
git clone https://github.com/jonathanacheampong569/us-labor-statistics-dashboard.git
cd us-labor-statistics-dashboard
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL printed in the terminal to view the dashboard. The app reads `data/labor_market.csv`, which is included in the repository.

## How the data updates

GitHub Actions checks the BLS Employment Situation report each day. When the CSV is missing any of the six indicators for the latest published month, the workflow runs `scripts/collect_bls.py`.

The script retrieves data from the BLS Public API, adds new months, and updates revised figures. It matches records by series ID and month to prevent duplicates. If the data changes, the workflow commits the updated `data/labor_market.csv` to GitHub. The Streamlit dashboard reads that saved file whenever someone opens it.
