INSERT INTO silver.occupations (
    uuid,
    sist_endret,
    level1,
    level2
)
SELECT
    uuid,
    CAST(sist_endret AS TIMESTAMPTZ),
    level1,
    level2
FROM :schema.:table
ON CONFLICT (uuid, sist_endret) DO UPDATE SET
    level1 = EXCLUDED.level1,
    level2 = EXCLUDED.level2;

