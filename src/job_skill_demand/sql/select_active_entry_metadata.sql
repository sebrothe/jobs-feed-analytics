-- Get active feed entries with their URL, UUID, and last modification timestamp
-- This is used to filter out entries that have already been ingested with the same sist_endret
WITH ranked_items AS (
    SELECT 
        url,
        _feed_entry_uuid as uuid,
        _feed_entry_sist_endret as sist_endret,
        _feed_entry_status as status, 
        ROW_NUMBER() OVER (
            PARTITION BY _feed_entry_uuid
            ORDER BY _feed_entry_sist_endret DESC
        ) as rn
    FROM bronze.feed_pages_and_items
)
SELECT DISTINCT url, uuid, sist_endret
FROM ranked_items
WHERE rn = 1 and status = 'ACTIVE';