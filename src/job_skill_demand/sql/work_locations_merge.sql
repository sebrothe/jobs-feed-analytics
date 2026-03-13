INSERT INTO silver.work_locations (
    uuid,
    sist_endret,
    country,
    address,
    city,
    postal_code,
    county,
    municipal
)
SELECT
    uuid,
    CAST(sist_endret AS TIMESTAMPTZ),
    country,
    address,
    city,
    postal_code,
    county,
    municipal
FROM :schema.:table
ON CONFLICT (uuid) DO UPDATE SET
    sist_endret = EXCLUDED.sist_endret,
    country = EXCLUDED.country,
    address = EXCLUDED.address,
    city = EXCLUDED.city,
    postal_code = EXCLUDED.postal_code,
    county = EXCLUDED.county,
    municipal = EXCLUDED.municipal;

