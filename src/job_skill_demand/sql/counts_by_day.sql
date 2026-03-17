-- Flow + stock metrics by day.
-- Flow: postings/positions published that day. Stock: postings/positions active that day.
WITH day_series AS (
    SELECT d::date AS day
    FROM generate_series(
        (SELECT MIN(published)::date FROM silver.feed_entries WHERE published IS NOT NULL),
        CURRENT_DATE,
        '1 day'::interval
    ) AS d
),
flow_per_day AS (
    SELECT
        CAST(published AS DATE) AS day,
        COUNT(DISTINCT uuid) AS total_job_postings,
        COALESCE(SUM(positioncount), 0)::INTEGER AS total_positions
    FROM silver.feed_entries
    WHERE published IS NOT NULL
    GROUP BY CAST(published AS DATE)
),
stock_per_day AS (
    SELECT
        ds.day,
        COUNT(DISTINCT fe.uuid) AS active_job_postings,
        COALESCE(SUM(fe.positioncount), 0)::INTEGER AS active_vacant_positions
    FROM day_series ds
    INNER JOIN silver.feed_entries fe
        ON fe.published IS NOT NULL
       AND CAST(fe.published AS DATE) <= ds.day
       AND (
           COALESCE(fe.when_inactive, fe.expires) IS NULL
           OR CAST(COALESCE(fe.when_inactive, fe.expires) AS DATE) >= ds.day
       )
    GROUP BY ds.day
)
INSERT INTO gold.counts_by_day (
    day,
    total_job_postings,
    total_positions,
    active_job_postings,
    active_vacant_positions
)
SELECT
    ds.day,
    COALESCE(f.total_job_postings, 0),
    COALESCE(f.total_positions, 0),
    s.active_job_postings,
    s.active_vacant_positions
FROM day_series ds
LEFT JOIN flow_per_day f ON ds.day = f.day
INNER JOIN stock_per_day s ON ds.day = s.day
ON CONFLICT (day) DO UPDATE SET
    total_job_postings = EXCLUDED.total_job_postings,
    total_positions = EXCLUDED.total_positions,
    active_job_postings = EXCLUDED.active_job_postings,
    active_vacant_positions = EXCLUDED.active_vacant_positions;
