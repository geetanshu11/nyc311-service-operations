# Rebuild in Power BI Desktop (optional)

**Status: supplied as a guide; not executed in Power BI Desktop.** There is no `.pbix` in this project. The verified application is Streamlit. The CSVs are generated and checked; the DAX below is suggested for a Desktop rebuild.

1. Generate `data/powerbi_requests.csv` with `python -m src.analyze --powerbi` from the project root after installing the requirements. The CSV is not tracked in Git. Use **Get data > Text/CSV** to load it and name the table **Requests**. The export contains all 273,379 cleaned requests, including quality flags.
2. In Power Query, set `unique_key`, `zip_code`, `agency`, `borough` and `complaint_type` to Text; `created_day` to Date; creation/closure/snapshot local columns to Date/Time; `closure_days` and `open_age_days` to Decimal Number; and all `is_*`, `valid_duration`, `eligible_30d` and `closed_within_30d` fields to True/False. Preserve blank durations as null, never zero.
3. Add the Calendar calculated table in `measures.dax`, mark it as the date table, and relate **Calendar[Date] (one)** to **Requests[created_day] (many)** with a single-direction filter. Create the YearMonth column and sort it by YearMonthSort. Use Calendar fields for date slicers.
4. Add the measures individually. Do not paste the whole file as one measure. Use the raw Requests table for medians/percentiles; never average the medians in aggregate CSVs.
5. Recreate the four report pages below. Use consistent teal/navy colors, clear units, and the captured timestamp in the subtitle. Sync agency/category/borough/date slicers across the first three pages.

| Page | Visuals | Interpretation |
|---|---|---|
| Executive Overview | Request count, closed share, open backlog, median days, 30-day closure; monthly trend; category bars | Selected intake, not all city requests |
| Agency Performance | Median/P90 by category; 30-day trend; aging; same-category borough table | No overall agency efficiency ranking |
| Geographic Investigation | Borough bars, ZIP/category table, optional map | Filter ZIP groups to >=100 requests and >=6 active months; counts are not per-capita rates |
| Operational Priorities | Three text cards from `reports/priorities.json`; supporting KPIs and limitations | Full-cohort recommendations; disable/remove slicers and label this fixed scope |

For ready-made persistence, distribution and aging tables, import matching files from `data/marts/`. These are **preaggregated full-cohort tables**. Keep them on clearly labeled fixed-scope pages unless you rebuild the calculation at the proper granularity. Do not imply the imported ZIP persistence counts dynamically respond to a monthly date slicer.

Default full-scope reconciliation targets:

| Measure | Expected |
|---|---:|
| Total Requests | 273,379 |
| Closed Requests | 255,309 |
| Open Requests | 18,067 |
| Unknown Status Requests | 3 |
| Valid Closure N | 255,291 |
| Median Closure Days | 2.773206 |
| P90 Closure Days | 54.934873 |
| Eligible 30D N | 271,620 |
| Closed Within 30D % | 81.656726% |

Use a standard map only if geographic settings and network access permit it; the Streamlit app supplies a no-network coordinate view. No paid Power BI service publishing is required for this local project. The exact Desktop UI may differ by version.

Official function references: [MEDIAN](https://learn.microsoft.com/en-us/dax/median-function-dax), [PERCENTILEX.INC](https://learn.microsoft.com/en-us/dax/percentilex-inc-function-dax).
