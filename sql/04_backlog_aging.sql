-- Current captured status of the 2024-2025 intake cohort, not citywide backlog.
WITH aging AS (
    SELECT agency, complaint_type, borough, open_age_days,
           CASE WHEN open_age_days IS NULL THEN 'Unknown age'
                WHEN open_age_days < 30 THEN '0-29 days'
                WHEN open_age_days < 90 THEN '30-89 days'
                WHEN open_age_days < 180 THEN '90-179 days'
                WHEN open_age_days < 365 THEN '180-364 days'
                ELSE '365+ days' END AS age_band
    FROM requests WHERE is_open
)
SELECT agency, complaint_type, borough, age_band, count(*) AS open_requests,
       median(open_age_days) AS median_age_days, max(open_age_days) AS maximum_age_days
FROM aging GROUP BY agency, complaint_type, borough, age_band
ORDER BY agency, complaint_type, borough, age_band;
