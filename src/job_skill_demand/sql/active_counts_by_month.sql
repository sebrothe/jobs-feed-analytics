-- Active job postings and vacant positions at month x (stock metrics).
-- A posting is active during month x if published <= end_of_month(x)
-- and (expires IS NULL OR expires >= start_of_month(x)).
WITH month_series AS (
    SELECT date_trunc('month', d)::date AS month
    FROM generate_series(
        (SELECT date_trunc('month', MIN(published))::date
         FROM silver.feed_entries
         WHERE published IS NOT NULL),
        date_trunc('month', CURRENT_DATE)::date,
        '1 month'::interval
    ) AS d
),
active_per_month AS (
    SELECT
        ms.month,
        COUNT(DISTINCT fe.uuid) AS active_job_postings,
        COALESCE(SUM(fe.positioncount), 0)::INTEGER AS active_vacant_positions
    FROM month_series ms
    INNER JOIN silver.feed_entries fe
        ON fe.published IS NOT NULL
       AND CAST(fe.published AS DATE) <= (ms.month + INTERVAL '1 month' - INTERVAL '1 day')::date
       AND (fe.expires IS NULL OR CAST(fe.expires AS DATE) >= ms.month)
    GROUP BY ms.month
)
INSERT INTO gold.active_counts_by_month (
    month,
    active_job_postings,
    active_vacant_positions
)
SELECT
    month,
    active_job_postings,
    active_vacant_positions
FROM active_per_month
ON CONFLICT (month) DO UPDATE SET
    active_job_postings = EXCLUDED.active_job_postings,
    active_vacant_positions = EXCLUDED.active_vacant_positions;
