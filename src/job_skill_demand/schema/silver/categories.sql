CREATE TABLE IF NOT EXISTS silver.categories (
    uuid TEXT,
    sist_endret TIMESTAMPTZ,
    row_number INTEGER,
    category_type TEXT,
    code TEXT,
    name TEXT,
    description TEXT,
    score TEXT,
);