-- All shares use the selected cohort. Closure-time denominator is explicit.
SELECT count(*) AS total_requests,
       count(*) FILTER (WHERE is_closed) AS closed_requests,
       count(*) FILTER (WHERE is_open) AS open_requests,
       count(*) FILTER (WHERE status_group = 'Canceled') AS canceled_requests,
       count(*) FILTER (WHERE status_group = 'Unknown') AS unknown_status_requests,
       100.0 * count(*) FILTER (WHERE is_closed) / nullif(count(*), 0) AS closed_pct,
       100.0 * count(*) FILTER (WHERE is_open) / nullif(count(*), 0) AS open_pct,
       count(closure_days) AS duration_n,
       median(closure_days) AS median_closure_days,
       quantile_cont(closure_days, .9) AS p90_closure_days,
       count(*) FILTER (WHERE is_open AND open_age_days >= 90) AS open_90plus,
       count(*) FILTER (WHERE eligible_30d) AS eligible_30d_n,
       100.0 * count(*) FILTER (WHERE closed_within_30d) /
           nullif(count(*) FILTER (WHERE eligible_30d), 0) AS closed_30d_pct,
       count(*) FILTER (WHERE valid_geo) AS valid_geo_n
FROM requests;
