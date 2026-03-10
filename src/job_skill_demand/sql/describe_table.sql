SELECT
    ordinal_position,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = %(schema)s
AND table_name = %(table)s
ORDER BY ordinal_position;
