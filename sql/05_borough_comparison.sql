SELECT borough, count(*) AS requests,
       100.0 * count(*) / sum(count(*)) OVER () AS workload_share_pct,
       count(*) FILTER (WHERE is_open) AS open_requests,
       100.0 * count(*) FILTER (WHERE is_open) / count(*) AS open_pct,
       count(closure_days) AS duration_n,
       CASE WHEN count(closure_days) >= 30 THEN median(closure_days) END AS median_closure_days,
       count(*) FILTER (WHERE valid_geo) AS mapped_requests
FROM requests GROUP BY borough ORDER BY requests DESC, borough;
