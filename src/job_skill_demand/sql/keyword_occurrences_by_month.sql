-- Keyword occurrences: flow + stock by month.
-- Flow: postings published that month that mention the keyword. Stock: active on last day of month.
-- Searches description only. Uses gold.keyword_patterns for single-pass matching.
WITH month_series AS (
    SELECT date_trunc('month', d)::date AS month
    FROM generate_series(
        date_trunc('month', (SELECT MIN(published) FROM silver.feed_entries WHERE published IS NOT NULL))::timestamp,
        date_trunc('month', CURRENT_DATE)::timestamp,
        '1 month'::interval
    ) AS d
),
keywords AS (
    SELECT DISTINCT keyword FROM gold.keyword_patterns
),
flow_keyword AS (
    SELECT
        date_trunc('month', fe.published)::date AS month,
        kp.keyword,
        COUNT(DISTINCT fe.uuid) AS total_job_postings,
        COALESCE(SUM(fe.positioncount), 0)::INTEGER AS total_positions
    FROM silver.feed_entries fe
    JOIN gold.keyword_patterns kp ON (
        (kp.match_type = 'ilike' AND COALESCE(fe.description, '') ILIKE kp.pattern)
        OR (kp.match_type = 'regex' AND COALESCE(fe.description, '') ~* kp.pattern)
    )
    WHERE fe.published IS NOT NULL
    GROUP BY date_trunc('month', fe.published)::date, kp.keyword
),
active_entries AS (
    SELECT
        ms.month,
        fe.uuid,
        fe.positioncount,
        COALESCE(fe.description, '') AS description
    FROM month_series ms
    INNER JOIN silver.feed_entries fe
        ON fe.published IS NOT NULL
       AND CAST(fe.published AS DATE) <= (ms.month + interval '1 month - 1 day')::date
       AND (
           COALESCE(fe.when_inactive, fe.expires) IS NULL
           OR CAST(COALESCE(fe.when_inactive, fe.expires) AS DATE) >= (ms.month + interval '1 month - 1 day')::date
       )
),
stock_keyword AS (
    SELECT
        ae.month,
        kp.keyword,
        COUNT(DISTINCT ae.uuid) AS active_job_postings,
        COALESCE(SUM(ae.positioncount), 0)::INTEGER AS active_vacant_positions
    FROM active_entries ae
    JOIN gold.keyword_patterns kp ON (
        (kp.match_type = 'ilike' AND ae.description ILIKE kp.pattern)
        OR (kp.match_type = 'regex' AND ae.description ~* kp.pattern)
    )
    GROUP BY ae.month, kp.keyword
),
all_month_keyword AS (
    SELECT ms.month, k.keyword FROM month_series ms CROSS JOIN keywords k
),
combined AS (
    SELECT
        amk.month,
        amk.keyword,
        COALESCE(f.total_job_postings, 0) AS total_job_postings,
        COALESCE(f.total_positions, 0) AS total_positions,
        COALESCE(s.active_job_postings, 0) AS active_job_postings,
        COALESCE(s.active_vacant_positions, 0) AS active_vacant_positions
    FROM all_month_keyword amk
    LEFT JOIN flow_keyword f ON amk.month = f.month AND amk.keyword = f.keyword
    LEFT JOIN stock_keyword s ON amk.month = s.month AND amk.keyword = s.keyword
)
INSERT INTO gold.keyword_occurrences_by_month (
    month,
    keyword,
    total_job_postings,
    total_positions,
    active_job_postings,
    active_vacant_positions
)
SELECT month, keyword, total_job_postings, total_positions, active_job_postings, active_vacant_positions
FROM combined
WHERE total_job_postings > 0 OR active_job_postings > 0
ON CONFLICT (month, keyword) DO UPDATE SET
    total_job_postings = EXCLUDED.total_job_postings,
    total_positions = EXCLUDED.total_positions,
    active_job_postings = EXCLUDED.active_job_postings,
    active_vacant_positions = EXCLUDED.active_vacant_positions;
