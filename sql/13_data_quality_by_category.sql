SELECT agency, complaint_type, count(*) AS requests,
       count(*) FILTER (WHERE negative_duration) AS negative_duration_n,
       count(*) FILTER (WHERE timestamp_uncertain) AS uncertain_dst_n,
       count(*) FILTER (WHERE open_with_close_date) AS open_with_close_date_n,
       count(*) FILTER (WHERE is_closed AND NOT valid_duration) AS closed_without_duration_n,
       count(*) FILTER (WHERE valid_duration AND closure_days = 0) AS zero_duration_n,
       100.0 * count(*) FILTER (WHERE valid_duration AND closure_days = 0) /
               nullif(count(closure_days), 0) AS zero_duration_pct_of_valid_closures,
       count(*) FILTER (WHERE NOT eligible_30d) AS excluded_from_30d_n,
       count(*) FILTER (WHERE NOT valid_geo) AS invalid_geo_n
FROM requests GROUP BY agency, complaint_type ORDER BY requests DESC;
