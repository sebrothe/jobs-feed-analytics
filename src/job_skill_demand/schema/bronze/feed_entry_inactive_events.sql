-- Tracks when we first observed a feed entry as INACTIVE in the feed pages.
-- Used to supplement silver.feed_entries.when_inactive for stock logic.
-- Populated from bronze.feed_pages_and_items after each crawl.
CREATE TABLE IF NOT EXISTS bronze.feed_entry_inactive_events (
    uuid TEXT PRIMARY KEY,
    sist_endret TIMESTAMPTZ NOT NULL
);
