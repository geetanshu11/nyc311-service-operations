-- Calendar LEFT JOIN preserves zero-volume months. LAG is then calendar-based.
WITH monthly AS (
    SELECT m.month, count(r.unique_key) AS requests,
           count(r.unique_key) FILTER (WHERE r.is_open) AS still_open_now,
           count(r.closure_days) AS duration_n,
           CASE WHEN count(r.closure_days) >= 30 THEN median(r.closure_days) END AS median_closure_days,
           CASE WHEN count(r.closure_days) >= 30 THEN quantile_cont(r.closure_days, .9) END AS p90_closure_days,
           count(r.unique_key) FILTER (WHERE eligible_30d) AS eligible_30d_n,
           CASE WHEN count(r.unique_key) FILTER (WHERE eligible_30d) >= 30
                THEN 100.0 * count(r.unique_key) FILTER (WHERE closed_within_30d) /
                     count(r.unique_key) FILTER (WHERE eligible_30d) END AS closed_30d_pct
    FROM dim_month m LEFT JOIN requests r ON r.created_month = m.month
    GROUP BY m.month
), prior AS (
    SELECT *, lag(requests) OVER (ORDER BY month) AS previous_month_requests,
              lag(requests, 12) OVER (ORDER BY month) AS previous_year_requests
    FROM monthly
)
SELECT *, 100.0 * (requests - previous_month_requests) / nullif(previous_month_requests, 0) AS mom_pct,
          100.0 * (requests - previous_year_requests) / nullif(previous_year_requests, 0) AS yoy_pct
FROM prior ORDER BY month;
