-- Get active feed entries with their URL, UUID, and last modification timestamp
-- This is used to filter out entries that have already been ingested with the same sist_endret
WITH ranked_items AS (
    SELECT 
        url,
        _feed_entry_uuid as entry_uuid,
        _feed_entry_sist_endret as entry_sist_endret,
        ROW_NUMBER() OVER (
            PARTITION BY _feed_entry_uuid
            ORDER BY date_modified DESC
        ) as rn
    FROM bronze.feed_pages_and_items
    WHERE _feed_entry_status = 'ACTIVE'
)
SELECT DISTINCT url, entry_uuid, entry_sist_endret
FROM ranked_items
WHERE rn = 1;