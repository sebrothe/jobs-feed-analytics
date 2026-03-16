CREATE TABLE IF NOT EXISTS gold.keyword_occurrences_by_month (
    month DATE,
    keyword TEXT,
    active_job_postings INTEGER,
    active_vacant_positions INTEGER,
    PRIMARY KEY (month, keyword)
);
