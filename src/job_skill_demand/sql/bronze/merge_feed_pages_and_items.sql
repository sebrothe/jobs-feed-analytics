MERGE bronze.feed_pages_and_items AS to_table
USING ? AS from_table
ON to_table.id = from_table.id
AND to_table.date_modified = TRY_CAST(from_table.date_modified AS TIMESTAMPTZ)

WHEN MATCHED THEN 
    UPDATE SET 
        to_table.url = from_table.url,
        to_table.title = from_table.title,
        to_table.content_text = from_table.content_text,
        to_table.status = from_table.status,
        to_table.business_name = from_table.business_name,
        to_table.municipal = from_table.municipal,

WHEN NOT MATCHED THEN
    INSERT (
        id,
        url,
        title,
        content_text,
        date_modified,
        status,
        business_name,
        municipal,
    )
    VALUES (
        from_table.id,
        from_table.url,
        from_table.title,
        from_table.content_text,
        TRY_CAST(from_table.date_modified AS TIMESTAMPTZ),
        from_table.status,
        from_table.business_name,
        from_table.municipal,
    );