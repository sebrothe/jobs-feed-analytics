-- Get latest active entries that have not yet been ingested
-- into bronze.feed_entries_and_ad_content with a matching sist_endret
-- within a small tolerance window.
--
-- This pushes the comparison of sist_endret fully into SQL so we
-- rely on the database's TIMESTAMPTZ semantics rather than pandas,
-- and treats small, systemic time skews between page and entry APIs
-- as the same logical version.

WITH ranked_items AS (
    SELECT
        url,
        _feed_entry_uuid        AS uuid,
        _feed_entry_sist_endret AS sist_endret,
        _feed_entry_status      AS status,
        ROW_NUMBER() OVER (
            PARTITION BY _feed_entry_uuid
            ORDER BY _feed_entry_sist_endret DESC
        ) AS rn
    FROM bronze.feed_pages_and_items
),
latest_active_entries AS (
    SELECT
        url,
        uuid,
        sist_endret
    FROM ranked_items
    WHERE rn = 1
      AND status = 'ACTIVE'
)
SELECT
    lae.url,
    lae.uuid,
    lae.sist_endret
FROM latest_active_entries lae
LEFT JOIN bronze.feed_entries_and_ad_content fe
    ON fe.uuid = lae.uuid
   AND ABS(
       EXTRACT(
           EPOCH FROM (fe.sist_endret - lae.sist_endret)
       )
   ) < 30
WHERE fe.uuid IS NULL;

