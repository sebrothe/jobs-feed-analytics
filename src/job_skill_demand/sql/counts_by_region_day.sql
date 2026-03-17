-- Flow + stock metrics by day and county.
-- Flow: postings/vacancies published that day in that county. Stock: active that day in that county.
WITH joined_table AS (
    SELECT
        l.uuid,
        r.county,
        l.positioncount,
        CAST(l.published AS DATE) AS published,
        l.expires,
        l.when_inactive
    FROM silver.feed_entries AS l
    INNER JOIN silver.work_locations AS r
        ON l.uuid = r.uuid
       AND l.sist_endret = r.sist_endret
    WHERE r.county IS NOT NULL
      AND UPPER(TRIM(COALESCE(r.country, ''))) = 'NORGE'
),
day_series AS (
    SELECT d::date AS day
    FROM generate_series(
        (SELECT MIN(published)::date FROM silver.feed_entries WHERE published IS NOT NULL),
        CURRENT_DATE,
        '1 day'::interval
    ) AS d
),
flow_per_day_region AS (
    SELECT
        published AS day,
        county,
        COUNT(DISTINCT uuid) AS total_job_postings,
        COALESCE(SUM(positioncount), 0)::INTEGER AS total_vacancies
    FROM joined_table
    WHERE published IS NOT NULL
    GROUP BY published, county
),
stock_per_day_region AS (
    SELECT
        ds.day,
        jt.county,
        COUNT(DISTINCT jt.uuid) AS active_job_postings,
        COALESCE(SUM(jt.positioncount), 0)::INTEGER AS active_vacant_positions
    FROM day_series ds
    INNER JOIN joined_table jt
        ON jt.published IS NOT NULL
       AND jt.published <= ds.day
       AND (
           COALESCE(jt.when_inactive, jt.expires) IS NULL
           OR CAST(COALESCE(jt.when_inactive, jt.expires) AS DATE) >= ds.day
       )
    GROUP BY ds.day, jt.county
),
all_day_county AS (
    SELECT day, county FROM flow_per_day_region
    UNION
    SELECT day, county FROM stock_per_day_region
)
INSERT INTO gold.counts_by_region_day (
    day,
    county,
    total_job_postings,
    total_vacancies,
    active_job_postings,
    active_vacant_positions
)
SELECT
    adc.day,
    adc.county,
    COALESCE(f.total_job_postings, 0),
    COALESCE(f.total_vacancies, 0),
    COALESCE(s.active_job_postings, 0),
    COALESCE(s.active_vacant_positions, 0)
FROM all_day_county adc
LEFT JOIN flow_per_day_region f ON adc.day = f.day AND adc.county = f.county
LEFT JOIN stock_per_day_region s ON adc.day = s.day AND adc.county = s.county
ON CONFLICT (day, county) DO UPDATE SET
    total_job_postings = EXCLUDED.total_job_postings,
    total_vacancies = EXCLUDED.total_vacancies,
    active_job_postings = EXCLUDED.active_job_postings,
    active_vacant_positions = EXCLUDED.active_vacant_positions;
