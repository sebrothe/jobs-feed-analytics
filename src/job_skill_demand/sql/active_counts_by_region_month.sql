-- Active job postings and vacant positions at month x, by region (stock metrics).
-- Same active-at-month logic as active_counts_by_month.sql.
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
joined_table AS (
    SELECT
        l.uuid,
        r.county,
        l.positioncount,
        l.published,
        l.expires
    FROM silver.feed_entries AS l
    INNER JOIN silver.work_locations AS r
        ON l.uuid = r.uuid
       AND l.sist_endret = r.sist_endret
    WHERE r.county IS NOT NULL
      AND UPPER(TRIM(COALESCE(r.country, ''))) = 'NORGE'
),
active_per_month_region AS (
    SELECT
        ms.month,
        jt.county,
        COUNT(DISTINCT jt.uuid) AS active_job_postings,
        COALESCE(SUM(jt.positioncount), 0)::INTEGER AS active_vacant_positions
    FROM month_series ms
    INNER JOIN joined_table jt
        ON jt.published IS NOT NULL
       AND CAST(jt.published AS DATE) <= (ms.month + INTERVAL '1 month' - INTERVAL '1 day')::date
       AND (jt.expires IS NULL OR CAST(jt.expires AS DATE) >= ms.month)
    GROUP BY ms.month, jt.county
)
INSERT INTO gold.active_counts_by_region_month (
    month,
    county,
    active_job_postings,
    active_vacant_positions
)
SELECT
    month,
    county,
    active_job_postings,
    active_vacant_positions
FROM active_per_month_region
ON CONFLICT (month, county) DO UPDATE SET
    active_job_postings = EXCLUDED.active_job_postings,
    active_vacant_positions = EXCLUDED.active_vacant_positions;
