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
ON CONFLICT (uuid) DO UPDATE SET
    sist_endret = EXCLUDED.sist_endret,
    level1 = EXCLUDED.level1,
    level2 = EXCLUDED.level2;

