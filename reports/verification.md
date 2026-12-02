# Executed verification

Verification was completed on **November 18, 2026 (America/New_York)** using Python 3.12 on Linux. A new isolated environment installed the unchanged `requirements.txt`. A temporary local Git repository and fresh clone checked the actual `.gitignore` behavior. The clone included the prepared Parquet and aggregate tables; **raw API pages and the full Power BI fact CSV were absent at test time**. No API requests or raw-data preparation were needed for this verification.

## Commands and observed results

All commands below ran using the fresh environment; project commands ran from the clean clone. The original source capture/build is separate from these final checks.

| Command or check | Actual result |
|---|---|
| `python -m pip install -r requirements.txt` | Completed successfully in the new Python 3.12 environment |
| `python -m pip check` | No broken requirements found |
| `python -m pytest -q` | **9 passed in 7.45s**; exact output in `test_results.txt` |
| `python -m src.analyze --powerbi` | All **14 SQL outputs** and the full fact CSV regenerated from Parquet |
| `python -m src.analyze --query sql/07_year_comparison.sql` | 10 category/year rows returned; exit code 0 |
| `python -m src.report` | Findings, priorities, memo and offline HTML regenerated; exit code 0 |
| `python -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8501` | Root HTML and `/_stcore/health` returned HTTP 200; health body `ok`; server stopped after verification |
| Original release raw-page integrity | All 14 decompressed page payloads matched the saved SHA-256 checksums |
| Preservation and report comparison | 64 protected source/data/SQL/report files unchanged; 18 regenerated outputs byte-identical; regenerated PDF text identical and still one page |

The 18 identical regenerated outputs are the 14 aggregate CSVs, full Power BI CSV, findings, priorities and Markdown memo. PDF metadata and generated HTML element IDs need not be byte-identical; the original delivered PDF and HTML were preserved. Exact metrics and comparison details are in `clone_verification.json`; package and server checks are in their corresponding JSON files.

## Confirmed figures

| Measure | Reproduced result |
|---|---:|
| Selected requests | 273,379 |
| Open at saved capture | 18,067 |
| Analytical SQL outputs | 14 |
| Tree-service open requests | 13,431 |
| Tree share of selected backlog | 74.33996% (74.3% rounded) |
| Flagged negative date sequences | 1,728 |
| Marked closed | 255,309 |
| Unknown status | 3 |
| Median valid closure time | 2.773206 days |
| P90 valid closure time | 54.934873 days |

Counts reconcile to the **saved source manifest**, grouped by category, agency and creation year. This verifies the released capture, not a new live API count. The capture remains November 17, 2026, 7:32 p.m. New York time. SQL metrics and dashboard metrics reconcile to independent Pandas calculations; no business calculation error was found.

## What the nine tests cover

1. Saved source counts by category/agency/year, and raw-page hashes when pages are present. In the clean clone, hash checks are intentionally conditional; all release pages were checked separately above.
2. Unique IDs, essential fields and the selected creation interval.
3. Independent Pandas duration/age calculations and exclusion of invalid intervals.
4. Small synthetic **test fixtures only** for duplicate reconciliation, missing/invalid dates, daylight-saving ambiguity, cancellation, unknown status, contradictory dates and future closure dates. Fixtures never enter the analytical data.
5. SQL/Pandas reconciliation of totals, statuses, median, P90, the 30-day denominator, category/borough/month/year rollups, aging and duration bands.
6. Prior-year monthly comparisons and minimum geographic sample sizes.
7. Filtered and empty SQL selections, including 2025 Bronx rodent requests.
8. Streamlit AppTest execution of all four pages; agency/category/borough/date filters; matching overview totals and backlog; empty selections; optional map construction; full-cohort priority text and labeling after a narrowed selection.
9. All supplied SQL tables agree numerically with fresh execution.

## Visual and platform limits

The available browser returned `net::ERR_CONNECTION_REFUSED` when opening the local Streamlit URL. Desktop interaction also encountered an accessibility-provider error. **Browser inspection of the four pages was unavailable; no dashboard screenshots were captured.** Chart rendering, readable spacing, overlap, browser interactions and external map-tile delivery are not visually verified. AppTest checks Python execution and widget behavior; HTTP checks server startup. Neither substitutes for a rendered browser test.

Windows 11 and Power BI Desktop were unavailable. README PowerShell commands are provided for Python 3.12 but were not executed on Windows. The original Power BI CSV export and suggested DAX were preserved during verification. The full fact CSV is not tracked in Git and can be regenerated; DAX is unexecuted and no `.pbix` is supplied. The offline coordinate view avoids dependence on map tiles.

Original build measurements remain available: preparation peaked at about **835 MB RSS** and analysis/full CSV export at about **698 MB RSS** on Linux. Those are historical environment-specific measurements, not new measurements or a Windows guarantee.

## Data-quality results are not all “clean”

There are 1,728 negative date sequences, 1,737 open records with supplied closure dates, 19 uncertain DST interpretations and 3 unknown statuses. Tests pass because these cases are detected and handled. They do not assert that the public source has no anomalies. Administrative closure, unavailable status history, reporting bias and geographic exposure remain analytical limitations. See `data_quality.json` and SQL 13.
