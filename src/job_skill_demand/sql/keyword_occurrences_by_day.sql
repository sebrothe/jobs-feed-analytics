-- Keyword occurrences: flow + stock by day.
-- Flow: postings published that day that mention the keyword. Stock: active that day that mention it.
WITH day_series AS (
    SELECT d::date AS day
    FROM generate_series(
        (SELECT MIN(published)::date FROM silver.feed_entries WHERE published IS NOT NULL),
        CURRENT_DATE,
        '1 day'::interval
    ) AS d
),
keywords AS (
    SELECT unnest(ARRAY[
        'AI', 'Databricks', 'Azure', 'AWS', 'GCP', 'Snowflake',
        'dbt', 'SQL', 'Python', 'ETL/ELT', 'Spark', 'Kafka', 'BigQuery', 'Terraform'
    ]::TEXT[]) AS keyword
),
flow_entries AS (
    SELECT
        CAST(fe.published AS DATE) AS day,
        fe.uuid,
        fe.positioncount,
        COALESCE(fe.title, '') || ' ' || COALESCE(fe.description, '') AS title_and_desc
    FROM silver.feed_entries fe
    WHERE fe.published IS NOT NULL
),
active_entries AS (
    SELECT
        ds.day,
        fe.uuid,
        fe.positioncount,
        COALESCE(fe.title, '') || ' ' || COALESCE(fe.description, '') AS title_and_desc
    FROM day_series ds
    INNER JOIN silver.feed_entries fe
        ON fe.published IS NOT NULL
       AND CAST(fe.published AS DATE) <= ds.day
       AND (
           COALESCE(fe.when_inactive, fe.expires) IS NULL
           OR CAST(COALESCE(fe.when_inactive, fe.expires) AS DATE) >= ds.day
       )
),
flow_keyword AS (
    SELECT day, 'AI'::TEXT AS keyword, COUNT(DISTINCT uuid) AS total_job_postings, COALESCE(SUM(positioncount), 0)::INTEGER AS total_positions
    FROM flow_entries WHERE title_and_desc ~* '\mAI\M' OR title_and_desc ~* '\mKI\M' OR title_and_desc ILIKE '%Kunstig intelligens%' GROUP BY day
    UNION ALL SELECT day, 'Databricks', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ILIKE '%Databricks%' GROUP BY day
    UNION ALL SELECT day, 'Azure', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ILIKE '%Azure%' GROUP BY day
    UNION ALL SELECT day, 'AWS', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ILIKE '%AWS%' GROUP BY day
    UNION ALL SELECT day, 'GCP', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ILIKE '%GCP%' OR title_and_desc ILIKE '%Google Cloud%' GROUP BY day
    UNION ALL SELECT day, 'Snowflake', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ILIKE '%Snowflake%' GROUP BY day
    UNION ALL SELECT day, 'dbt', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ~* '\mdbt\M' GROUP BY day
    UNION ALL SELECT day, 'SQL', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ILIKE '%SQL%' GROUP BY day
    UNION ALL SELECT day, 'Python', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ILIKE '%python%' GROUP BY day
    UNION ALL SELECT day, 'ETL/ELT', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ~* '\mETL\M' OR title_and_desc ~* '\mELT\M' GROUP BY day
    UNION ALL SELECT day, 'Spark', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ILIKE '%Spark%' GROUP BY day
    UNION ALL SELECT day, 'Kafka', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ILIKE '%Kafka%' GROUP BY day
    UNION ALL SELECT day, 'BigQuery', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ILIKE '%BigQuery%' GROUP BY day
    UNION ALL SELECT day, 'Terraform', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM flow_entries WHERE title_and_desc ILIKE '%Terraform%' GROUP BY day
),
stock_keyword AS (
    SELECT day, 'AI'::TEXT AS keyword, COUNT(DISTINCT uuid) AS active_job_postings, COALESCE(SUM(positioncount), 0)::INTEGER AS active_vacant_positions
    FROM active_entries WHERE title_and_desc ~* '\mAI\M' OR title_and_desc ~* '\mKI\M' OR title_and_desc ILIKE '%Kunstig intelligens%' GROUP BY day
    UNION ALL SELECT day, 'Databricks', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ILIKE '%Databricks%' GROUP BY day
    UNION ALL SELECT day, 'Azure', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ILIKE '%Azure%' GROUP BY day
    UNION ALL SELECT day, 'AWS', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ILIKE '%AWS%' GROUP BY day
    UNION ALL SELECT day, 'GCP', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ILIKE '%GCP%' OR title_and_desc ILIKE '%Google Cloud%' GROUP BY day
    UNION ALL SELECT day, 'Snowflake', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ILIKE '%Snowflake%' GROUP BY day
    UNION ALL SELECT day, 'dbt', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ~* '\mdbt\M' GROUP BY day
    UNION ALL SELECT day, 'SQL', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ILIKE '%SQL%' GROUP BY day
    UNION ALL SELECT day, 'Python', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ILIKE '%python%' GROUP BY day
    UNION ALL SELECT day, 'ETL/ELT', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ~* '\mETL\M' OR title_and_desc ~* '\mELT\M' GROUP BY day
    UNION ALL SELECT day, 'Spark', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ILIKE '%Spark%' GROUP BY day
    UNION ALL SELECT day, 'Kafka', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ILIKE '%Kafka%' GROUP BY day
    UNION ALL SELECT day, 'BigQuery', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ILIKE '%BigQuery%' GROUP BY day
    UNION ALL SELECT day, 'Terraform', COUNT(DISTINCT uuid), COALESCE(SUM(positioncount), 0)::INTEGER FROM active_entries WHERE title_and_desc ILIKE '%Terraform%' GROUP BY day
),
all_day_keyword AS (
    SELECT ds.day, k.keyword FROM day_series ds CROSS JOIN keywords k
),
combined AS (
    SELECT
        adk.day,
        adk.keyword,
        COALESCE(f.total_job_postings, 0) AS total_job_postings,
        COALESCE(f.total_positions, 0) AS total_positions,
        COALESCE(s.active_job_postings, 0) AS active_job_postings,
        COALESCE(s.active_vacant_positions, 0) AS active_vacant_positions
    FROM all_day_keyword adk
    LEFT JOIN flow_keyword f ON adk.day = f.day AND adk.keyword = f.keyword
    LEFT JOIN stock_keyword s ON adk.day = s.day AND adk.keyword = s.keyword
)
INSERT INTO gold.keyword_occurrences_by_day (
    day,
    keyword,
    total_job_postings,
    total_positions,
    active_job_postings,
    active_vacant_positions
)
SELECT day, keyword, total_job_postings, total_positions, active_job_postings, active_vacant_positions
FROM combined
WHERE total_job_postings > 0 OR active_job_postings > 0
ON CONFLICT (day, keyword) DO UPDATE SET
    total_job_postings = EXCLUDED.total_job_postings,
    total_positions = EXCLUDED.total_positions,
    active_job_postings = EXCLUDED.active_job_postings,
    active_vacant_positions = EXCLUDED.active_vacant_positions;
