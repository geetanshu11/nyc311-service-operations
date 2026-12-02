# NYC 311: findings and management recommendations

**Cohort:** 273,379 requests created January 1, 2024 through December 31, 2025 in five selected categories, with no borough filter or random sampling. **Status capture:** November 17, 2026, 07:32 PM America/New_York. The capture spans several minutes, not one transactional database snapshot.

## What the analysis shows

| Service category | Requests | Still open | Median days | P90 days | Eligible n | Closed in 30d |
|---|---:|---:|---:|---:|---:|---:|
| Missed Collection | 75,913 | 0 | 2.27 | 9.08 | 75,912 | 99.64% |
| Rodent | 71,038 | 402 | 0.00 | 4.71 | 71,032 | 98.65% |
| Street Light Condition | 64,716 | 4,234 | 7.50 | 82.65 | 62,968 | 78.82% |
| Overgrown Tree/Branches | 41,237 | 9,935 | 21.52 | 262.06 | 41,234 | 41.39% |
| Dead/Dying Tree | 20,475 | 3,496 | 21.09 | 298.96 | 20,474 | 45.83% |

Closure durations use valid, closed records only (overall n=255,291); open cases do not enter those percentiles. The 30-day measure uses eligible known outcomes (overall n=271,620), includes currently open cases with consistent dates as not closed, and excludes unknown/canceled/inconsistent outcomes. It is an analysis threshold, not an official SLA. These percentages describe recorded administrative closure.

1. **The overall median hides a long tail and substantial legacy backlog.** 93.39% are marked closed, but 18,067 remain in open statuses. Median valid closure is 2.77 days versus a 54.93-day P90. 17,340 open requests are at least 365 days old; one open request has uncertain DST timing. This is backlog from 2024–2025 intake only, excluding 2026 and earlier intake. Source: SQL 01 and 04.

2. **Tree services carry a disproportionate share of this cohort's backlog.** DPR's two categories comprise 61,712 requests (22.6% of intake) and 13,431 open requests (74.3% of backlog). Overgrown-tree P90 is 262.1 days; dead/dying-tree P90 is 299.0 days. This is a queue-review signal, not an agency efficiency ranking. Source: SQL 03 and 04.

3. **Comparable service categories reveal geographic differences worth checking.** Brooklyn overgrown-tree requests have a 22.5% recorded 30-day closure share (eligible n=14,483), versus 42.8% in Queens (n=16,339). ZIP 11234 has 1,529 overgrown-tree requests across 24 months, with 591 still open in this capture. These are postal-area patterns; severity, tree inventory and reporting propensity are not controlled. Source: SQL 06 and 09.

4. **Tree-category performance moved in opposite directions.** Dead/dying-tree 30-day closure declined from 48.39% in 2024 to 43.39% in 2025 (-5.00 percentage points). Overgrown-tree closure improved by 6.54 points, from 38.36% to 44.91%. Equal 30-day windows reduce unequal follow-up bias, but do not adjust for case mix or prove a causal improvement. Source: SQL 07.

5. **Missed collection is the largest workload and is growing.** It accounts for 27.77% of selected intake; volume rose 30.49% year over year. ZIP 10314 increased from 633 to 1,036 requests; inspect its monthly persistence alongside that growth. All captured collection requests are closed; recurring area-level demand still merits investigation. Source: SQL 03, 06, 07 and 14.

6. **Street-light records require a status/date audit before stronger conclusions.** There are 1,728 negative date sequences, all with Pending status, plus 9 additional open requests with closure dates. All 1,737 are counted as open based on status and excluded from the equal-window measure. No negative duration is included in a closure-time statistic. Overall street-light 30-day share excludes 1,748 records. Source: SQL 13 and data_quality.json.

7. **A zero-day rodent median is a warning about metric interpretation.** 42,360 valid closed rodent records (59.97%) have identical creation and closure timestamps. That explains the zero median; it does not demonstrate instantaneous remediation. ZIP 10035 has 3,539 rodent requests across 24 months, 4.98% of this category's intake. An inspection/outcome data join is needed before claiming effectiveness. Source: SQL 06 and 13.

## Three priorities

The ordering is an analyst judgment, not a weighted score or a model: prioritize backlog concentration and persistence first, operational/data-quality risk second, then high-volume demand growth. No causal or cost-saving claim is made.

### 1. Reconcile the aging tree-service queue

**Observed:** The two tree categories contain 13,431 open requests (74.3% of this cohort's backlog) from 22.6% of its intake. 12,991 are at least a year old. Brooklyn overgrown-tree requests have a 22.5% 30-day closure share versus 42.8% in Queens.

**Possible explanation:** The queue may include long-running work, differences in case severity, or stale administrative records; these data cannot distinguish them.

**Next investigation:** Review the oldest Brooklyn and Queens cases with work orders and field outcomes. Start the persistent-demand review in ZIP 11234, then compare the same problem details and severity before proposing resources.

Owner: DPR operations. Evidence: 03_agency_category; 04_backlog_aging; 06_geographic_persistence; 09_comparable_boroughs.

### 2. Audit street-light status and delayed closures

**Observed:** Street lights have 4,234 open requests and an 82.7-day P90 among valid closures. 1,728 Pending records have closure dates before creation. Manhattan's eligible 30-day closure share is 67.4%.

**Possible explanation:** Date/status inconsistencies could reflect linked tickets or workflow conventions; long durations may have different operational causes.

**Next investigation:** Reconcile contradictory timestamps against source work orders first. Then review Manhattan cases closed after 90 days and the Bronx/Queens open queues by problem detail, repair dependency, and field completion.

Owner: DOT operations + data steward. Evidence: 03_agency_category; 04_backlog_aging; 09_comparable_boroughs; 13_data_quality_by_category.

### 3. Investigate rising missed-collection demand

**Observed:** Requests increased from 32,936 in 2024 to 42,977 in 2025 (+30.5%). ZIP 10314 rose from 633 to 1,036. All 75,913 captured requests are marked closed.

**Possible explanation:** Demand changes could reflect service exposure, collection practices, reporting behavior, or coding changes; recorded closure cannot establish lasting resolution.

**Next investigation:** Compare repeated reports in ZIP 10314 with collection calendars, route completion and problem details. Determine whether demand growth represents repeated service gaps or changed reporting before changing staffing.

Owner: DSNY borough operations. Evidence: 06_geographic_persistence; 07_year_comparison; 14_zip_year_changes.

## Limits and next data needed

The source is a service-request register, not a census of incidents or agency work orders. Multiple requests may describe one incident; a postal area is not a neighborhood. Population, infrastructure exposure, severity, field outcomes, collection schedules and historical status transitions are absent. Missing ZIPs and invalid coordinates remain in citywide metrics, but are excluded from the corresponding geographic views. Long durations are retained rather than trimmed. The historical backlog chart estimates one creation-to-closure interval and excludes inconsistent records; it cannot reproduce reopenings. Current non-closed status is a review queue, not proof of an untreated field condition. A snapshot of old intake cannot describe the total current city backlog.

The public API can revise historical records. Exact reproducibility uses the included saved capture and checksums. A fresh download is a new snapshot and may change results. The fixed recommendations must be reviewed after a refresh.

**Sources:** [NYC 311 official dataset](https://data.cityofnewyork.us/d/erm2-nwe9); official attached 2025 data dictionary in `data/source/official_data_dictionary.xlsx`; API schema and capture queries in `data/source/`. All business numbers above come from downloaded request records and executable SQL, not published example statistics.
