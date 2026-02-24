CREATE TABLE IF NOT EXISTS bronze.feed_pages_and_items (
        id TEXT,
        url TEXT,
        title TEXT,
        content_text TEXT,
        date_modified TIMESTAMPTZ,
        status TEXT,
        businessname TEXT,
        municipal TEXT,
);