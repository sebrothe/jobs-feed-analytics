-- Populate bronze.feed_entry_inactive_events from feed_pages_and_items.
-- Records (uuid, sist_endret) when we observe status = 'INACTIVE'.
-- Only for entries we have data on (exist in bronze.feed_entries_and_ad_content).
-- Keeps the earliest sist_endret per uuid (first time we saw it inactive).
WITH ranked_items AS (
    SELECT
        _feed_entry_uuid AS uuid,
        _feed_entry_sist_endret AS sist_endret,
        _feed_entry_status AS status,
        ROW_NUMBER() OVER (
            PARTITION BY _feed_entry_uuid
            ORDER BY _feed_entry_sist_endret DESC
        ) AS rn
    FROM bronze.feed_pages_and_items
    WHERE _feed_entry_uuid IS NOT NULL
),
inactive_entries AS (
    SELECT DISTINCT ON (ri.uuid) ri.uuid, ri.sist_endret
    FROM ranked_items ri
    INNER JOIN bronze.feed_entries_and_ad_content fe ON fe.uuid = ri.uuid
    WHERE ri.rn = 1 AND ri.status = 'INACTIVE'
    ORDER BY ri.uuid, ri.sist_endret ASC
)
INSERT INTO bronze.feed_entry_inactive_events (uuid, sist_endret)
SELECT uuid, sist_endret
FROM inactive_entries
ON CONFLICT (uuid) DO UPDATE SET
    sist_endret = LEAST(
        feed_entry_inactive_events.sist_endret,
        EXCLUDED.sist_endret
    );
