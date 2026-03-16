WITH joined_table AS (
    SELECT
        l.uuid,
        r.county,
        l.positioncount,
        CAST(l.published AS DATE) AS published
    FROM silver.feed_entries AS l
    INNER JOIN silver.work_locations AS r
        ON l.uuid = r.uuid
       AND l.sist_endret = r.sist_endret
    WHERE r.county IS NOT NULL
      AND UPPER(TRIM(COALESCE(r.country, ''))) = 'NORGE'
),
aggregations AS (
    SELECT
        published,
        county,
        COUNT(DISTINCT uuid) AS total_job_postings,
        SUM(positioncount) AS total_vacancies
    FROM joined_table
    GROUP BY published, county
)
INSERT INTO gold.counts_by_region (
    published,
    county,
    total_job_postings,
    total_vacancies
)
SELECT
    published,
    county,
    total_job_postings,
    total_vacancies
FROM aggregations
ON CONFLICT (published, county) DO UPDATE SET
    total_job_postings = EXCLUDED.total_job_postings,
    total_vacancies = EXCLUDED.total_vacancies;
