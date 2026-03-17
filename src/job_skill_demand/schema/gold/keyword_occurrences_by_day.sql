-- Flow + stock metrics by day and keyword.
-- Flow: postings published that day that mention the keyword. Stock: active that day that mention it.
CREATE TABLE IF NOT EXISTS gold.keyword_occurrences_by_day (
    day DATE,
    keyword TEXT,
    total_job_postings INTEGER,
    total_positions INTEGER,
    active_job_postings INTEGER,
    active_vacant_positions INTEGER,
    PRIMARY KEY (day, keyword)
);
