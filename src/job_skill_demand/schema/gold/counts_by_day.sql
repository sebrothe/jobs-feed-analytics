-- Flow + stock metrics by day.
-- Flow: postings/positions published that day. Stock: postings/positions active that day.
CREATE TABLE IF NOT EXISTS gold.counts_by_day (
    day DATE PRIMARY KEY,
    total_job_postings INTEGER,
    total_positions INTEGER,
    active_job_postings INTEGER,
    active_vacant_positions INTEGER
);
