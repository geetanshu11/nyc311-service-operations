# Scope, preparation and metric definitions

## Reproducible capture

- Dataset: NYC311, `erm2-nwe9`, [official portal](https://data.cityofnewyork.us/d/erm2-nwe9).
- API used: `https://data.cityofnewyork.us/resource/erm2-nwe9.json` (SODA resource endpoint; anonymous access was verified for this capture).
- Full intake period: `[2024-01-01 00:00:00, 2026-01-01 00:00:00)` in source floating local time.
- Exact categories: `Missed Collection`, `Rodent`, `Street Light Condition`, `Overgrown Tree/Branches`, `Dead/Dying Tree`.
- Include every matching borough, including unknown geography. Exclude other categories and creation years. Select 14 fields, not all 44 schema columns.
- Four agencies appear: DSNY, DOHMH, DOT, DPR. Each selected category maps to one agency in this capture.
- Categories were chosen before detailed KPI investigation for manageable volume, citywide coverage, environmental/maintenance operations and contrasting workflows. This is a purposive service-category scope, not a statistical sample of all 311.
- Ordered keyset pagination: `unique_key ASC`, then `unique_key > last_key`, with 20,000 rows per page. The key is text; pagination preserves its API lexical ordering. Fourteen saved pages contain 273,379 records.
- Source grouped counts were checked before and after capture, then reconciled to local category/agency/year totals. This catches coverage gaps; it cannot prevent status changes during a live API capture.
- The authoritative query URLs, filters, selected fields, row counts, retrieval start/end, per-page retrieval times and SHA-256 payload hashes are in `data/source/capture_manifest.json`. Hashes cover uncompressed response bytes.
- Final reference time: **2026-11-18T00:32:43.220209Z = November 17, 2026, 19:32:43 America/New_York**. Do not use the computer's current date to recalculate this snapshot's ages.

## Dictionary and schema

The official attachment `311_ServiceRequest_2020-present_DataDictionary_Updated_2025.xlsx` is saved as `data/source/official_data_dictionary.xlsx`. Its Column Information sheet was read alongside the actual `/api/views/erm2-nwe9.json` schema. The capture checks that all required API fields exist.

| Source field | Use |
|---|---|
| `unique_key` | Unique request identifier; not the caller's service-request number |
| `created_date`, `closed_date` | Creation and recorded agency closure timestamps |
| `agency`, `agency_name` | Responding agency; canonical names joined from the four-agency lookup |
| `complaint_type`, `descriptor` | Problem/category and problem detail; displayed labels changed but API names did not |
| `status` | Current administrative status; separate from whether a closure date happens to be populated |
| `incident_zip`, `borough`, `community_board` | Location fields; no geocoding of missing entries |
| `latitude`, `longitude` | Plausibility-tested geographic coordinates |
| `resolution_action_updated_date` | Used to choose the latest known action when duplicate IDs occur |

The official dictionary describes `due_date` as an expected agency update, not necessarily a completion deadline. It is deliberately not used as a universal resolution SLA. Sources: [NYC schema update notice](https://www.nyc.gov/opendata/news/all-news/311-Service-Requests-Updates) and saved dictionary.

## Cleaning decisions

The code uses Pandas string types for IDs/ZIPs and preserves missing values. Duplicate IDs are reconciled by latest `resolution_action_updated_date`, then closure date, then input order; the dropped count is reported. No duplicates occurred in this capture. Missing ID/creation/agency/category or out-of-scope records are quarantined. None occurred here. Coverage failures stop the pipeline for review rather than silently publishing a smaller cohort.

Socrata timestamps are floating and do not carry an offset. **Interpreting them as America/New_York is an analytical convention**, consistent with the city's local data, not a timezone field supplied by the API. Local times are converted to UTC before calculating elapsed seconds, so normal DST crossings are handled. Ambiguous or nonexistent local times are not guessed: elapsed measures are null and records remain in request counts. Nineteen records have uncertain local-time interpretation; 18 are closed and one is open.

Closed status defines a recorded closure. Open, Assigned, Pending, In Progress, In-Progress and Started are open states. Canceled/Cancelled form a separate state. Unrecognized/missing states are Unknown, not automatically open. This capture has 255,309 Closed, 18,067 Open and 3 Unknown; no cancellations.

All 1,728 negative intervals belong to Pending street-light records. Nine further Assigned street-light records have closure dates. **Status wins for backlog classification**; these 1,737 conflicting records remain visible and flagged. Only Closed records with valid, nonnegative, nonfuture UTC intervals enter closure-time calculations. Valid zero and very long durations are retained.

ZIPs require five digits (ZIP+4 suffixes are removed); otherwise use UNKNOWN. Boroughs must match one of the five official names. Coordinates must fall within latitude 40.45–40.95 and longitude -74.30 to -73.65. This is a plausibility box, not a city-boundary validation. There are 2,882 missing/invalid ZIPs, 390 unknown boroughs and 4,493 missing/invalid coordinate pairs. Geographic exclusions never reduce the main request totals.

## KPI contract

| Metric | Numerator / calculation | Denominator / exclusions |
|---|---|---|
| Requests | One cleaned unique ID | Selected intake scope |
| Recorded closed share | Status group Closed | All selected requests, including unknown status |
| Still-open backlog / share | Known open statuses at capture | Count / all selected requests; excludes Canceled and Unknown |
| Closure days | `(closed_utc - created_utc).seconds / 86400` | Closed, valid timestamps, nonnegative, not future |
| Median / P90 closure | Exact median / continuous 90th percentile | Usable closed durations only; not eventual time for all requests |
| Open age | Capture UTC minus creation UTC in days | Open requests with usable creation time; one unknown-age case remains in backlog |
| 30-day eligible | At least 30 days observed; valid closed outcome or a consistent open record | Excludes unknown/canceled states, DST uncertainty, invalid closed dates, open records with any supplied closure date |
| Closed within 30 days | Eligible valid closures with duration <=30 days | All eligible requests, including consistent open cases as not closed |
| Workload share | Group requests | All requests in selected scope |
| Month/year volume change | `(current - previous) / previous ×100` | Same selected category/geography; no rate when prior count is zero/missing |
| 30-day change | Current share minus prior share | Percentage points, not percent growth |

Overall valid closure-time n=255,291; 30-day eligible n=271,620. The latter excludes 1,759 records. Dates and eligibility are frozen to the capture, not refreshed by opening the dashboard. Thirty days is not an SLA or a promise of field completion. Current open status may also follow a reopening; without status history it cannot identify earlier closure events.

Published group medians/percentiles and 30-day shares require at least 30 usable observations. Comparable borough groups require at least 100 requests. ZIP/category persistence requires at least 100 requests in at least 6 active months; `months_with_5plus` adds a persistence signal. ZIP year-over-year comparisons require at least 100 requests in each year. These are screening thresholds, not statistical significance tests. The offline overview's overall median is descriptive and has no small-group threshold.

## Trends and geography

Monthly trends join a complete monthly calendar to intake, then use `LAG(1)` and `LAG(12)`. Zeros remain actual zero-volume months. Dashboard date filters select whole months. Year-over-year comparisons are blank if the comparison year is outside the selected range.

The historical backlog chart is explicitly an **estimated intake-cohort queue** from one creation/closure interval, not observed historical statuses. At each next-month boundary it counts known usable records created earlier and not closed before that boundary. It excludes contradictory, canceled, unknown and invalid intervals. Reopenings and transfers cannot be reconstructed; requests created before 2024 are absent. It is exploratory support, not evidence for the three management priorities.

ZIPs are postal areas, not named neighborhoods. No external boundary dataset is silently joined. Map points are rounded into 0.005-degree cells (roughly 0.4–0.6 km); only cells containing at least 10 selected requests are shown. The interactive coordinate view needs no network; the optional OpenStreetMap basemap does. Missing geography stays in workload counts. No caller identities or incident addresses were downloaded.

All categorical comparisons are descriptive. Differences in severity, exposure, available infrastructure and reporting behavior remain possible explanations. The source alone cannot establish why an agency's outcome differs, whether repeated reports are separate incidents, whether a physical problem was fixed, or what staffing/budget would change outcomes.
