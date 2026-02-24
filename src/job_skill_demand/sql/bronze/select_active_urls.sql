SELECT DISTINCT url
FROM bronze.feed_pages_and_items
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY id
    ORDER BY date_modified DESC, (status='ACTIVE') ASC
) = 1
AND status = 'ACTIVE';