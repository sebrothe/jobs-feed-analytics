WITH daily_aggregations AS (
    SELECT
        CAST(published AS DATE) AS published,
        COUNT(DISTINCT uuid) AS total_job_postings,
        COALESCE(SUM(positioncount), 0)::INTEGER AS total_positions
    FROM silver.feed_entries
    WHERE published IS NOT NULL
    GROUP BY CAST(published AS DATE)
)
INSERT INTO gold.aggregated_counts (
    published,
    total_positions,
    total_job_postings
)
SELECT
    published,
    total_positions,
    total_job_postings
FROM daily_aggregations
ON CONFLICT (published) DO UPDATE SET
    total_positions = EXCLUDED.total_positions,
    total_job_postings = EXCLUDED.total_job_postings;
