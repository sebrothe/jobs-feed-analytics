CREATE TABLE IF NOT EXISTS silver.categories (
    uuid TEXT,
    sist_endret TIMESTAMPTZ,
    category_type TEXT,
    code TEXT,
    name TEXT,
    description TEXT,
    score TEXT,
    PRIMARY KEY (uuid, category_type)
);
