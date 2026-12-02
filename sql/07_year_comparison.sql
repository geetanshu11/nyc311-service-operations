-- Equal 30-day horizons are more comparable than eventual closed-only medians.
WITH annual AS (
    SELECT agency, complaint_type, created_year, count(*) AS requests,
           count(closure_days) AS duration_n,
           CASE WHEN count(closure_days) >= 30 THEN median(closure_days) END AS median_closure_days,
           count(*) FILTER (WHERE eligible_30d) AS eligible_30d_n,
           CASE WHEN count(*) FILTER (WHERE eligible_30d) >= 30
                THEN 100.0 * count(*) FILTER (WHERE closed_within_30d) /
                     count(*) FILTER (WHERE eligible_30d) END AS closed_30d_pct
    FROM requests GROUP BY agency, complaint_type, created_year
)
SELECT a.*, b.requests AS prior_year_requests, b.closed_30d_pct AS prior_closed_30d_pct,
       100.0 * (a.requests - b.requests) / nullif(b.requests, 0) AS volume_yoy_pct,
       a.closed_30d_pct - b.closed_30d_pct AS closure_30d_change_pp
FROM annual a LEFT JOIN annual b ON a.agency = b.agency AND a.complaint_type = b.complaint_type
                                AND a.created_year = b.created_year + 1
ORDER BY a.agency, a.complaint_type, a.created_year;
