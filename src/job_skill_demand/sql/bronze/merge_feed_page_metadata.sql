MERGE bronze.feed_page_metadata AS to_table
USING ? AS from_table
ON to_table.id = from_table.id

WHEN MATCHED THEN 
    UPDATE SET 
        version = from_table.version,
        title = from_table.title,
        home_page_url = from_table.home_page_url,
        feed_url = from_table.feed_url,
        description = from_table.description,
        next_url = from_table.next_url,
        id = from_table.id,
        next_id = from_table.next_id,
        date = TRY_CAST(from_table.date AS TIMESTAMPTZ),
        etag = from_table.etag,
        last_modified = TRY_CAST(from_table.last_modified AS TIMESTAMPTZ),

WHEN NOT MATCHED THEN
    INSERT (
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
        last_modified,
    )
    VALUES (
        from_table.version,
        from_table.title,
        from_table.home_page_url,
        from_table.feed_url,
        from_table.description,
        from_table.next_url,
        from_table.id,
        from_table.next_id,
        TRY_CAST(from_table.date AS TIMESTAMPTZ),
        from_table.etag,
        TRY_CAST(from_table.last_modified AS TIMESTAMPTZ),
    );