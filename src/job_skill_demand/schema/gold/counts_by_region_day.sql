-- Flow + stock metrics by day and county.
-- Flow: postings/vacancies published that day in that county. Stock: active that day in that county.
CREATE TABLE IF NOT EXISTS gold.counts_by_region_day (
    day DATE,
    county TEXT,
    total_job_postings INTEGER,
    total_vacancies INTEGER,
    active_job_postings INTEGER,
    active_vacant_positions INTEGER,
    PRIMARY KEY (day, county)
);
