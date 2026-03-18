CREATE TABLE IF NOT EXISTS silver.feed_entries (
    uuid TEXT PRIMARY KEY,
    sist_endret TIMESTAMPTZ,
    status TEXT,
    published TIMESTAMPTZ,
    expires TIMESTAMPTZ,
    when_inactive TIMESTAMPTZ,
    updated TIMESTAMPTZ,
    title TEXT,
    description TEXT,
    sourceurl TEXT,
    source TEXT,
    application_url TEXT,
    application_due TEXT,
    jobtitle TEXT,
    link TEXT,
    employer_homepage TEXT,
    employer_orgnr TEXT,
    employer_description TEXT,
    employer_name TEXT,
    engagementtype TEXT,
    extent TEXT,
    starttime TEXT,
    positioncount INT,
    sector TEXT
);

-- Additive schema repair for existing deployments (idempotent)
ALTER TABLE silver.feed_entries ADD COLUMN IF NOT EXISTS when_inactive TIMESTAMPTZ;
