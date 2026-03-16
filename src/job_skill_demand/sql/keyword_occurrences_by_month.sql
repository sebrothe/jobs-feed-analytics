-- Keyword occurrences in job descriptions (title + description) by month (stock metrics).
-- Same active-at-month logic as active_counts_by_month.sql.
-- Keywords: AI (AI, KI, Kunstig intelligens), cloud (Databricks, Azure, AWS, GCP, Snowflake),
-- tools/skills (dbt, SQL, Python, ETL, ELT).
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
active_entries AS (
    SELECT
        ms.month,
        fe.uuid,
        fe.positioncount,
        COALESCE(fe.title, '') || ' ' || COALESCE(fe.description, '') AS title_and_desc
    FROM month_series ms
    INNER JOIN silver.feed_entries fe
        ON fe.published IS NOT NULL
       AND CAST(fe.published AS DATE) <= (ms.month + INTERVAL '1 month' - INTERVAL '1 day')::date
       AND (fe.expires IS NULL OR CAST(fe.expires AS DATE) >= ms.month)
),
keyword_counts AS (
    SELECT
        month,
        'AI'::TEXT AS keyword,
        COUNT(DISTINCT uuid) AS active_job_postings,
        COALESCE(SUM(positioncount), 0)::INTEGER AS active_vacant_positions
    FROM active_entries
    WHERE title_and_desc ~* '\mAI\M'
       OR title_and_desc ~* '\mKI\M'
       OR title_and_desc ILIKE '%Kunstig intelligens%'
    GROUP BY month
    UNION ALL
    SELECT month, 'Databricks', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER
    FROM active_entries WHERE title_and_desc ILIKE '%Databricks%'
    GROUP BY month
    UNION ALL
    SELECT month, 'Azure', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER
    FROM active_entries WHERE title_and_desc ILIKE '%Azure%'
    GROUP BY month
    UNION ALL
    SELECT month, 'AWS', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER
    FROM active_entries WHERE title_and_desc ILIKE '%AWS%'
    GROUP BY month
    UNION ALL
    SELECT month, 'GCP', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER
    FROM active_entries
    WHERE title_and_desc ILIKE '%GCP%' OR title_and_desc ILIKE '%Google Cloud%'
    GROUP BY month
    UNION ALL
    SELECT month, 'Snowflake', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER
    FROM active_entries WHERE title_and_desc ILIKE '%Snowflake%'
    GROUP BY month
    UNION ALL
    SELECT month, 'dbt', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER
    FROM active_entries WHERE title_and_desc ~* '\mdbt\M'
    GROUP BY month
    UNION ALL
    SELECT month, 'SQL', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER
    FROM active_entries WHERE title_and_desc ~* '\mSQL\M'
    GROUP BY month
    UNION ALL
    SELECT month, 'Python', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER
    FROM active_entries WHERE title_and_desc ILIKE '%python%'
    GROUP BY month
    UNION ALL
    SELECT month, 'ETL', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER
    FROM active_entries WHERE title_and_desc ~* '\mETL\M'
    GROUP BY month
    UNION ALL
    SELECT month, 'ELT', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER
    FROM active_entries WHERE title_and_desc ~* '\mELT\M'
    GROUP BY month
)
INSERT INTO gold.keyword_occurrences_by_month (
    month,
    keyword,
    active_job_postings,
    active_vacant_positions
)
SELECT
    month,
    keyword,
    active_job_postings,
    active_vacant_positions
FROM keyword_counts
ON CONFLICT (month, keyword) DO UPDATE SET
    active_job_postings = EXCLUDED.active_job_postings,
    active_vacant_positions = EXCLUDED.active_vacant_positions;
