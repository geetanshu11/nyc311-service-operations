-- ZIPs are postal areas, not neighborhoods. Recurrence here is area/category
-- persistence, not proof of repeated incidents at an identical location.
WITH zip_months AS (
    SELECT borough, zip_code, agency, complaint_type, created_month,
           count(*) AS requests, count(*) FILTER (WHERE is_open) AS open_requests
    FROM requests WHERE zip_code != 'UNKNOWN' AND borough != 'UNKNOWN'
    GROUP BY borough, zip_code, agency, complaint_type, created_month
), persistent AS (
    SELECT borough, zip_code, agency, complaint_type, sum(requests)::BIGINT AS requests,
           sum(open_requests)::BIGINT AS open_requests, count(*) AS active_months,
           count(*) FILTER (WHERE requests >= 5) AS months_with_5plus,
           max(requests) AS peak_month_requests
    FROM zip_months GROUP BY borough, zip_code, agency, complaint_type
), totals AS (
    SELECT agency, complaint_type, count(*) AS category_requests FROM requests
    GROUP BY agency, complaint_type
)
SELECT p.*, t.category_requests,
       100.0 * p.requests / t.category_requests AS category_share_pct,
       100.0 * p.open_requests / p.requests AS open_pct,
       dense_rank() OVER (PARTITION BY p.agency, p.complaint_type ORDER BY p.requests DESC) AS zip_volume_rank
FROM persistent p JOIN totals t USING (agency, complaint_type)
WHERE p.requests >= 100 AND p.active_months >= 6
ORDER BY p.requests DESC, p.agency, p.complaint_type, p.borough, p.zip_code;
