-- Estimated cohort backlog, using one creation/closure interval per request.
-- Reopenings, transfers and historical status transitions cannot be reconstructed.
-- Ambiguous/invalid closure intervals and canceled/unknown statuses are excluded.
WITH usable AS (
    SELECT * FROM requests WHERE created_utc IS NOT NULL
        AND ((is_open AND NOT open_with_close_date) OR valid_duration)
), boundaries AS (
    SELECT month, (month + INTERVAL '1 month') AT TIME ZONE 'America/New_York' AS next_month_utc
    FROM dim_month
)
SELECT b.month, count(r.unique_key) AS estimated_cohort_open_at_month_end
FROM boundaries b LEFT JOIN usable r ON r.created_utc::TIMESTAMPTZ < b.next_month_utc
    AND (r.closed_utc IS NULL OR r.closed_utc::TIMESTAMPTZ >= b.next_month_utc)
GROUP BY b.month ORDER BY b.month;
