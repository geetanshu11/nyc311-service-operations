SELECT agency, complaint_type,
       CASE WHEN closure_days < 1 THEN '<1 day'
            WHEN closure_days <= 7 THEN '1-7 days'
            WHEN closure_days <= 30 THEN '>7-30 days'
            WHEN closure_days <= 90 THEN '>30-90 days' ELSE '>90 days' END AS closure_band,
       count(*) AS requests
FROM requests WHERE valid_duration
GROUP BY agency, complaint_type, closure_band ORDER BY agency, complaint_type, closure_band;
