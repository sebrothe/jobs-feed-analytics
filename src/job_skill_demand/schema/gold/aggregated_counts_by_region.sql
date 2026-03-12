CREATE TABLE IF NOT EXISTS gold.aggregated_counts_by_region (
    published DATE,
    county TEXT,
    total_job_postings INTEGER,
    total_vacancies INTEGER,
    PRIMARY KEY (published, county)
);
