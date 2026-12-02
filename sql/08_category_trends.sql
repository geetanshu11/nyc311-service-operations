WITH monthly AS (
    SELECT agency, complaint_type, created_month AS month, count(*) AS requests,
           count(*) FILTER (WHERE is_open) AS still_open_now,
           count(closure_days) AS duration_n,
           CASE WHEN count(closure_days) >= 30 THEN median(closure_days) END AS median_closure_days,
           count(*) FILTER (WHERE eligible_30d) AS eligible_30d_n,
           CASE WHEN count(*) FILTER (WHERE eligible_30d) >= 30
                THEN 100.0 * count(*) FILTER (WHERE closed_within_30d) /
                     count(*) FILTER (WHERE eligible_30d) END AS closed_30d_pct
    FROM requests GROUP BY agency, complaint_type, created_month
)
SELECT * FROM monthly ORDER BY agency, complaint_type, month;
