CREATE TABLE IF NOT EXISTS silver.work_locations (
    uuid TEXT,
    sist_endret TIMESTAMPTZ,
    country TEXT,
    address TEXT,
    city TEXT,
    postal_code TEXT,
    county TEXT,
    municipal TEXT,
    PRIMARY KEY (uuid)
);
