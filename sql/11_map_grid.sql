-- Geographically aggregated public requests; suppress cells with fewer than 10.
SELECT map_lat, map_lon, count(*) AS requests, count(*) FILTER (WHERE is_open) AS open_requests,
       100.0 * count(*) FILTER (WHERE is_open) / count(*) AS open_pct
FROM requests WHERE valid_geo
GROUP BY map_lat, map_lon HAVING count(*) >= 10 ORDER BY requests DESC, map_lat, map_lon;
