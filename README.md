# NYC 311 Service Operations

A data analytics project examining 273,379 NYC 311 service requests across five complaint categories. It explores closure times, recurring demand and open backlogs.

## Features

- Collects and prepares service request data.
- Stores a cleaned analytical snapshot in Parquet.
- Uses DuckDB and SQL for analysis and data-quality checks.
- Compares request trends across boroughs, categories and years.
- Provides a Streamlit dashboard and an offline HTML report.

## Tech stack

Python, Pandas, SQL, DuckDB, Parquet, Streamlit, Plotly and pytest.

## Run locally

Requires Python 3.12. Run in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

Open http://localhost:8501.

The prepared dataset is included. You can also open [the offline dashboard](reports/dashboard_snapshot.html) without running the application.

## Data

[NYC Open Data / NYC 311](https://data.cityofnewyork.us/d/erm2-nwe9). Requests were created during 2024–2025, with statuses captured November 17, 2026. The five selected categories do not represent the entire city's workload.

At capture, 18,067 requests were open. A closed request does not necessarily mean the issue was resolved. See [findings](reports/findings.md) and [methodology](reports/methodology.md).

This is an independent project, not affiliated with the city.
