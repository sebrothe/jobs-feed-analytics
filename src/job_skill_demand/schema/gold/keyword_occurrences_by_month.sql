-- Flow + stock metrics by month and keyword.
-- Flow: postings published that month that mention the keyword. Stock: active on last day of month.
CREATE TABLE IF NOT EXISTS gold.keyword_occurrences_by_month (
    month DATE,
    keyword TEXT,
    total_job_postings INTEGER,
    total_positions INTEGER,
    active_job_postings INTEGER,
    active_vacant_positions INTEGER,
    PRIMARY KEY (month, keyword)
);
