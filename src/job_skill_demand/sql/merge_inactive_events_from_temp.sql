-- Merge inactive events from temp table into bronze.feed_entry_inactive_events.
-- Used when ingest_feed_entries fetches an entry and the response has status != 'ACTIVE'.
INSERT INTO bronze.feed_entry_inactive_events (uuid, sist_endret)
SELECT uuid, CAST(sist_endret AS TIMESTAMPTZ)
FROM :schema.:table
ON CONFLICT (uuid) DO UPDATE SET
    sist_endret = LEAST(
        feed_entry_inactive_events.sist_endret,
        EXCLUDED.sist_endret
    );
