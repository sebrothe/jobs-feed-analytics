INSERT INTO bronze.feed_pages_and_items (
    id,
    url,
    title,
    content_text,
    date_modified,
    _feed_entry_uuid,
    _feed_entry_status,
    _feed_entry_title,
    _feed_entry_business_name,
    _feed_entry_municipal,
    _feed_entry_sist_endret
)
SELECT
    id,
    url,
    title,
    content_text,
    CAST(date_modified AS TIMESTAMPTZ),
    _feed_entry_uuid,
    _feed_entry_status,
    _feed_entry_title,
    _feed_entry_business_name,
    _feed_entry_municipal,
    CAST(_feed_entry_sist_endret AS TIMESTAMPTZ)
FROM :schema.:table
ON CONFLICT (id, date_modified) DO UPDATE SET
    url = EXCLUDED.url,
    title = EXCLUDED.title,
    content_text = EXCLUDED.content_text,
    _feed_entry_uuid = EXCLUDED._feed_entry_uuid,
    _feed_entry_status = EXCLUDED._feed_entry_status,
    _feed_entry_title = EXCLUDED._feed_entry_title,
    _feed_entry_business_name = EXCLUDED._feed_entry_business_name,
    _feed_entry_municipal = EXCLUDED._feed_entry_municipal,
    _feed_entry_sist_endret = EXCLUDED._feed_entry_sist_endret;
