CREATE TABLE IF NOT EXISTS silver.occupations (
    uuid TEXT,
    sist_endret TIMESTAMPTZ,
    level1 TEXT,
    level2 TEXT,
    PRIMARY KEY (uuid)
);
