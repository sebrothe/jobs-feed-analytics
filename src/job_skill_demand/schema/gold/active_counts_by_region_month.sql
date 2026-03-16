CREATE TABLE IF NOT EXISTS gold.active_counts_by_region_month (
    month DATE,
    county TEXT,
    active_job_postings INTEGER,
    active_vacant_positions INTEGER,
    PRIMARY KEY (month, county)
);
