INSERT INTO silver.categories (
    uuid,
    sist_endret,
    category_type,
    code,
    name,
    description,
    score
)
SELECT
    uuid,
    CAST(sist_endret AS TIMESTAMPTZ),
    category_type,
    code,
    name,
    description,
    score
FROM :schema.:table
ON CONFLICT (uuid, sist_endret, category_type, code) DO UPDATE SET
    name = EXCLUDED.name,
    description = EXCLUDED.description,
    score = EXCLUDED.score;

