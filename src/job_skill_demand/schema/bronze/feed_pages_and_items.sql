CREATE TABLE IF NOT EXISTS bronze.feed_pages_and_items (
        id TEXT,
        url TEXT,
        title TEXT,
        content_text TEXT,
        date_modified TIMESTAMPTZ,
        _feed_entry_uuid TEXT,
        _feed_entry_status TEXT,
        _feed_entry_title TEXT,
        _feed_entry_business_name TEXT,
        _feed_entry_municipal TEXT,
        _feed_entry_sist_endret TIMESTAMPTZ,
        UNIQUE(id, date_modified)
);
