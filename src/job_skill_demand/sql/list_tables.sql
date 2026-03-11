SELECT table_type, table_name
FROM information_schema.tables
WHERE table_schema = %(schema)s
ORDER BY table_type, table_name;
