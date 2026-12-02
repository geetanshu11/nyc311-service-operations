# NYC 311 — Service Accountability & Operations Intelligence

Analysis of **273,379 NYC 311 service requests** to identify closure delays, recurring demand and open backlogs.

**Stack:** Python, Pandas, DuckDB, SQL, Streamlit, Plotly and pytest. No cloud account, Docker or paid service.

## Start here

Open **`reports/dashboard_snapshot.html`** in a browser for a self-contained, four-page dashboard snapshot with interactive charts. It works offline. Read **`reports/executive_memo.pdf`** for the one-page recommendation.

The full **Streamlit dashboard** adds agency, category, borough and month filters, table downloads, and an optional street basemap. Start it using the commands below.

## Scope and findings

[Official NYC Open Data source](https://data.cityofnewyork.us/d/erm2-nwe9). All requests created **January 1, 2024–December 31, 2025** in five categories, across every borough: Missed Collection, Rodent, Street Light Condition, Overgrown Tree/Branches, and Dead/Dying Tree. No random sampling. Current statuses were captured **November 17, 2026, 7:32 p.m. New York time**. Other categories and creation years are excluded, so this is not the whole city's workload or backlog.

- **18,067 requests remain open**; 93.39% are marked closed and 3 have unknown status. Median valid closure is 2.77 days, but the 90th percentile is 54.93 days.
- Tree-service categories hold **13,431 open requests: 74.3% of backlog from 22.6% of intake**. Investigate old queues and verify field outcomes in Brooklyn and Queens.
- Missed Collection grew **30.49%**, from 32,936 requests in 2024 to 42,977 in 2025. ZIP 10314 increased from 633 to 1,036, despite every captured collection request being marked closed.
- **1,728 street-light requests have closure dates before creation**. These remain flagged in the workload and open-status counts; they never enter valid closure-time statistics.
- **59.97% of valid closed rodent records have zero elapsed time**. A zero-day median cannot establish immediate remediation.

See `reports/findings.md` for seven findings, exact denominators, three priorities and limitations. A closed request is not proof of a fix; repeated reports in a ZIP are not proof of repeated incidents. Agencies handle different work, so there is no overall efficiency ranking. The 30-day closure measure is an analytical comparison window, not an official SLA.

## Run on Windows 11 / PowerShell

Use **64-bit Python 3.12**. Extract the ZIP or clone the repository, then open PowerShell in the project folder (the folder containing this README and `requirements.txt`).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

Open **http://localhost:8501**. Keep PowerShell open while using the app. Press **Ctrl+C** to stop. These commands use the virtual environment directly; activation and PowerShell execution-policy changes are unnecessary. If port 8501 is busy, append `--server.port 8502` and use that port.

Both the ZIP and a Git clone include the complete prepared Parquet snapshot, so no API download or raw-data preparation is needed. Dependency installation needs internet; charts and analysis then work locally. Only the optional street basemap and live-source refresh need internet. If `py -3.12` is unavailable, install official Python 3.12 from [python.org](https://www.python.org/downloads/) and reopen PowerShell.

## Run from the prepared snapshot (ZIP or Git clone)

After installing requirements, run these commands from the project folder. Use a second PowerShell window if Streamlit is running. They read the supplied Parquet snapshot and require neither raw API pages nor an API connection.

```powershell
# Execute all 14 SQL queries and regenerate the aggregate CSVs.
.\.venv\Scripts\python.exe -m src.analyze

# Rebuild the findings, PDF memo and offline dashboard snapshot.
.\.venv\Scripts\python.exe -m src.report

# Run the validation and Streamlit application checks.
.\.venv\Scripts\python.exe -m pytest -q

# Run a single SQL query.
.\.venv\Scripts\python.exe -m src.analyze --query sql/07_year_comparison.sql

# Optional: also export the full Power BI fact CSV (about 100 MB).
.\.venv\Scripts\python.exe -m src.analyze --powerbi
```

On macOS/Linux, create a Python 3.12 environment and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

## Optional: rebuild from raw responses

**Exact saved-capture rebuild:** the original full release contained 14 compressed source pages in `data/raw/`. They are not included in this repository or its GitHub ZIP download. If the original saved pages are available, run:

```powershell
.\.venv\Scripts\python.exe -m src.prepare
.\.venv\Scripts\python.exe -m src.analyze --powerbi
.\.venv\Scripts\python.exe -m src.report
.\.venv\Scripts\python.exe -m pytest -q
```

For an exact rebuild, restore `data/raw/` from the original matching release archive first. Preparation checks page hashes against the supplied manifest. Running from the prepared snapshot does not require this step.

**New live capture:** use a separate project copy, move `data/raw/` (if present) and `data/source/capture_manifest.json` aside, and run `.\.venv\Scripts\python.exe -m src.download`, followed by the four commands above. The downloader refuses to overwrite existing pages. A fresh capture can change historical statuses and results; preserve the released snapshot and review the interpretation after refresh. See `reports/methodology.md` for exact filters and definitions.

## What's included

| Folder | Purpose |
|---|---|
| `src/` | Download, prepare, execute SQL, generate reports |
| `sql/` | 14 executable queries: CTEs, joins, windows, percentiles, conditional counts and comparisons |
| `dashboard/` | Four-page Streamlit application |
| `tests/` | Focused data, calculation, aggregation and dashboard checks |
| `data/processed/` | Complete compact analytical Parquet snapshot |
| `data/marts/` | Power BI-ready aggregate CSV tables |
| `data/source/` | Official dictionary, verified schema, capture queries, timestamps and checksums |
| `data/raw/` | Compressed source pages for exact offline rebuilding; ignored by Git |
| `powerbi/` | Suggested DAX and a short Desktop rebuild guide |

`data/powerbi_requests.csv` is excluded from this repository; generate it with `--powerbi`. Git tracks the compact Parquet and small aggregate tables, not raw pages or large CSVs. For a Git clone without raw pages, use the prepared snapshot or download a fresh capture.

## Verification and practical limits

**Historical verification (November 18, 2026):** 9 pytest tests passed in a clean local Git clone with raw pages absent. Checks cover all four Streamlit pages, agency/category/borough/date filters, empty selections and full-cohort priority labeling. All 14 SQL outputs and reports were regenerated from the supplied snapshot. The 273,379 rows reconcile to saved source counts by category, agency and year; SQL metrics reconcile with independent Pandas calculations. Details: `reports/verification.md` and `reports/test_results.txt`. Changes are listed in `CHANGELOG.md`.

Original Linux preparation peak memory was about **835 MB**; analysis plus full CSV export used about **698 MB**. These measurements are environment-specific, not a Windows guarantee. Python 3.12/Linux was tested; Windows commands were not executed on Windows. The available browser could not connect to the local Streamlit server, so browser layout, chart rendering and map-tile delivery remain unverified; no dashboard screenshots are supplied. AppTest verifies application execution and widget behavior, not browser rendering. The original one-page PDF was preserved.

Power BI Desktop was unavailable. No `.pbix` is claimed or supplied; DAX is suggested and unexecuted. The Streamlit dashboard and offline HTML provide the working visual outputs.

Source credit: NYC311 / NYC Open Data. Independent portfolio project; no City affiliation or endorsement. Official schema labels now say “Problem” and “Problem Detail”; the verified API names remain `complaint_type` and `descriptor`.
