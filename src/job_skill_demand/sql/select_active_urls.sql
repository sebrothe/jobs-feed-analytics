WITH ranked_items AS (
    SELECT
        url,
        id,
        date_modified,
        _feed_entry_status,
        ROW_NUMBER() OVER (
            PARTITION BY id
            ORDER BY date_modified DESC, (_feed_entry_status='ACTIVE') ASC
        ) as rn
    FROM bronze.feed_pages_and_items
    WHERE _feed_entry_status = 'ACTIVE'
)
SELECT DISTINCT url
FROM ranked_items
WHERE rn = 1;
