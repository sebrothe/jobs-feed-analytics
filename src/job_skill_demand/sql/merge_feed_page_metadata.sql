INSERT INTO bronze.feed_page_metadata (
    version,
    title,
    home_page_url,
    feed_url,
    description,
    next_url,
    id,
    next_id,
    date,
    etag,
    last_modified
)
SELECT
    version,
    title,
    home_page_url,
    feed_url,
    description,
    next_url,
    id,
    next_id,
    CAST(date AS TIMESTAMPTZ),
    etag,
    CAST(last_modified AS TIMESTAMPTZ)
FROM :schema.:table
ON CONFLICT (id) DO UPDATE SET
    version = EXCLUDED.version,
    title = EXCLUDED.title,
    home_page_url = EXCLUDED.home_page_url,
    feed_url = EXCLUDED.feed_url,
    description = EXCLUDED.description,
    next_url = EXCLUDED.next_url,
    next_id = EXCLUDED.next_id,
    date = EXCLUDED.date,
    etag = EXCLUDED.etag,
    last_modified = EXCLUDED.last_modified;
