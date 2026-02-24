SELECT *
FROM bronze.feed_page_metadata
ORDER BY _fetched_at DESC
WHERE next_feed_page_id IN (NULL, '', 'NULL')
LIMIT 1;