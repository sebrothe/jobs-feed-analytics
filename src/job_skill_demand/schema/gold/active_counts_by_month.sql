CREATE TABLE IF NOT EXISTS gold.active_counts_by_month (
    month DATE PRIMARY KEY,
    active_job_postings INTEGER,
    active_vacant_positions INTEGER
);
