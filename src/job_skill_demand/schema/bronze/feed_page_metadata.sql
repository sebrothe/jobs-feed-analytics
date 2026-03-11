CREATE TABLE IF NOT EXISTS bronze.feed_page_metadata (
        version TEXT,
        title TEXT,
        home_page_url TEXT,
        feed_url TEXT,
        description TEXT,
        next_url TEXT,
        id TEXT PRIMARY KEY,
        next_id TEXT,
        date TIMESTAMPTZ,
        etag TEXT,
        last_modified TIMESTAMPTZ
);
