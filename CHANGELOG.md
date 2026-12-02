# Updates — November 18, 2026

- Made the prepared-snapshot workflow the default in the README. A Git clone can run the app, all SQL, reports and tests without ignored raw files. Exact raw rebuilding and a new live capture have separate instructions.
- Replaced “today’s status” / “still open now” in the monthly-chart presentation with the saved capture date context. Corrected the missing-Parquet help message to explain restoration before raw rebuilding.
- Extended the existing dashboard test to check agency, category, borough and date filters, plus full-cohort priority labeling. The suite remains nine focused tests.
- Verified a fresh Python 3.12 environment and clean local Git clone; refreshed test and server evidence in `reports/`.

The 273,379-row snapshot, five categories, 14 SQL files, preparation/analysis/report scripts, analytical outputs, findings, memo and Power BI instructions are unchanged. No API data was downloaded during these updates.

**Remaining limits:** the available browser could not connect to the local Streamlit server. No dashboard screenshots were captured or supplied; browser layout and rendering remain unverified. AppTest is application verification, not visual verification. Windows 11 and Power BI Desktop were unavailable; their instructions/DAX were not executed.
