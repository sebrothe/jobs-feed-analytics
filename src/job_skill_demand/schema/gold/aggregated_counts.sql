CREATE TABLE IF NOT EXISTS gold.aggregated_counts (
    published TIMESTAMP PRIMARY KEY,
    total_positions INTEGER,
    total_job_postings INTEGER
);
