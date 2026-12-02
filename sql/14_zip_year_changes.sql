-- Compare postal-area demand, not failure rates. Require >=100 requests in BOTH years.
WITH annual AS (
    SELECT agency, complaint_type, borough, zip_code, created_year, count(*) AS requests
    FROM requests WHERE zip_code != 'UNKNOWN' AND borough != 'UNKNOWN'
    GROUP BY agency, complaint_type, borough, zip_code, created_year
)
SELECT a.agency, a.complaint_type, a.borough, a.zip_code, a.created_year,
       a.requests, b.requests AS prior_year_requests, a.requests - b.requests AS request_change,
       100.0 * (a.requests - b.requests) / b.requests AS volume_yoy_pct,
       dense_rank() OVER (PARTITION BY a.agency, a.complaint_type
                         ORDER BY a.requests - b.requests DESC) AS growth_rank
FROM annual a JOIN annual b ON a.agency = b.agency AND a.complaint_type = b.complaint_type
    AND a.borough = b.borough AND a.zip_code = b.zip_code AND a.created_year = b.created_year + 1
WHERE a.requests >= 100 AND b.requests >= 100
ORDER BY a.agency, a.complaint_type, growth_rank, a.borough, a.zip_code, a.created_year;
