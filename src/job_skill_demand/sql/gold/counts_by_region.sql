WITH active_entries AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY uuid
            ORDER BY sist_endret DESC
        ) AS row_number
    FROM silver.feed_entries
    WHERE status = 'ACTIVE'
),
latest_data AS (
    SELECT 
        uuid,
        _fetched_at,
        COALESCE(TRY_CAST(positioncount AS INT), 0) AS positioncount,
        TO_CHAR(TRY_CAST(published AS DATE), 'YYYY-MM-DD') AS published
    FROM active_entries
    WHERE row_number = 1
),
joined_table AS (
    SELECT
        left.uuid, 
        right.county, 
        left.positioncount, 
        left.published 
        FROM latest_data AS left
        LEFT JOIN silver.work_locations right
        ON left.uuid = right.uuid 
        AND left.sist_endret = right.sist_endret
        WHERE right.county IS NOT NULL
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

CREATE OR REPLACE TABLE gold.counts_by_region
SELECT 
     published, 
     county, 
     total_job_postings, 
     total_vacancies
FROM aggregations;


