-- Diagnostic query to compare sist_endret between
-- bronze.feed_pages_and_items and bronze.feed_entries_and_ad_content.
--
-- This can be used in a notebook or manually to understand
-- where the timestamps diverge for the same UUID.

WITH latest_pages AS (
    SELECT
        _feed_entry_uuid        AS uuid,
        _feed_entry_sist_endret AS sist_endret_page,
        ROW_NUMBER() OVER (
            PARTITION BY _feed_entry_uuid
            ORDER BY _feed_entry_sist_endret DESC
        ) AS rn
    FROM bronze.feed_pages_and_items
),
latest_entries AS (
    SELECT
        uuid,
        sist_endret AS sist_endret_entry,
        ROW_NUMBER() OVER (
            PARTITION BY uuid
            ORDER BY sist_endret DESC
        ) AS rn
    FROM bronze.feed_entries_and_ad_content
)
SELECT
    lp.uuid,
    lp.sist_endret_page,
    le.sist_endret_entry,
    EXTRACT(EPOCH FROM (le.sist_endret_entry - lp.sist_endret_page)) AS diff_seconds
FROM latest_pages lp
INNER JOIN latest_entries le
    ON le.uuid = lp.uuid
   AND le.rn = 1
WHERE lp.rn = 1
order by diff_seconds desc;

