-- Comparisons stay within each agency AND category. Counts >=100; timings n>=30.
WITH comparable AS (
    SELECT agency, complaint_type, borough, count(*) AS requests,
           count(*) FILTER (WHERE is_open) AS open_requests,
           count(closure_days) AS duration_n,
           CASE WHEN count(closure_days) >= 30 THEN median(closure_days) END AS median_closure_days,
           count(*) FILTER (WHERE eligible_30d) AS eligible_30d_n,
           CASE WHEN count(*) FILTER (WHERE eligible_30d) >= 30
                THEN 100.0 * count(*) FILTER (WHERE closed_within_30d) /
                     count(*) FILTER (WHERE eligible_30d) END AS closed_30d_pct
    FROM requests WHERE borough != 'UNKNOWN'
    GROUP BY agency, complaint_type, borough HAVING count(*) >= 100
)
SELECT *, dense_rank() OVER (PARTITION BY agency, complaint_type ORDER BY open_requests DESC) AS backlog_rank
FROM comparable ORDER BY agency, complaint_type, backlog_rank, borough;
