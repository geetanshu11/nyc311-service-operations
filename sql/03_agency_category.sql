-- Never interpret this as a cross-agency efficiency league table: case mix differs.
WITH groups AS (
    SELECT agency, complaint_type, count(*) AS requests,
           count(*) FILTER (WHERE is_closed) AS closed_requests,
           count(*) FILTER (WHERE is_open) AS open_requests,
           count(closure_days) AS duration_n,
           CASE WHEN count(closure_days) >= 30 THEN median(closure_days) END AS median_closure_days,
           CASE WHEN count(closure_days) >= 30 THEN quantile_cont(closure_days, .9) END AS p90_closure_days,
           count(*) FILTER (WHERE is_open AND open_age_days >= 90) AS open_90plus,
           count(*) FILTER (WHERE eligible_30d) AS eligible_30d_n,
           CASE WHEN count(*) FILTER (WHERE eligible_30d) >= 30
                THEN 100.0 * count(*) FILTER (WHERE closed_within_30d) /
                     count(*) FILTER (WHERE eligible_30d) END AS closed_30d_pct
    FROM requests GROUP BY agency, complaint_type
)
SELECT g.*, a.agency_name,
       100.0 * g.requests / sum(g.requests) OVER () AS workload_share_pct,
       100.0 * g.open_requests / g.requests AS open_pct,
       dense_rank() OVER (PARTITION BY g.agency ORDER BY g.requests DESC) AS volume_rank_within_agency
FROM groups g LEFT JOIN dim_agency a USING (agency)
ORDER BY requests DESC, g.agency, g.complaint_type;
