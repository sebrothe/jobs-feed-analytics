import logging
from datetime import datetime
from urllib.parse import urljoin

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from job_skill_demand.utils.sql_resources import _read_sql
from job_skill_demand.functions.database import _execute_sql_merge, _validate_df
from job_skill_demand.functions.api import _fetch_feed_url
from job_skill_demand.functions.transform import _standard_colnames

API_BASE_URL = "https://pam-stilling-feed.nav.no"
FEED_PAGE_URL = "/api/v1/feed"

logger = logging.getLogger(__name__)


def _read_all_metadata(con: Connection) -> pd.DataFrame:
    """Read all feed page metadata from the database.

    Retrieves all rows from the feed_page_metadata table in the bronze schema
    and logs the count of metadata entries.

    Args:
        con: SQLAlchemy database connection.

    Returns:
        pd.DataFrame: DataFrame containing all feed page metadata rows.
    """
    df = pd.read_sql_table(
        table_name="feed_page_metadata",
        con=con,
        schema="bronze",
    )
    logger.info(f"feed_page_metadata contains {len(df)} rows")
    return df


def latest_metadata_from_db(
    con: Connection,
) -> pd.DataFrame:
    """Retrieve the most recently processed feed page metadata.

    Fetches all metadata, selects the most recent by date
    (and id as tiebreaker), and logs if multiple entries exist.

    Args:
        con: SQLAlchemy database connection.

    Returns:
        pd.DataFrame: Single-row DataFrame with the latest metadata.

    Raises:
        RuntimeError: If no metadata is found in the database.
    """
    try:
        all_meta = _read_all_metadata(con)
    except ValueError as e:
        if "Table feed_page_metadata not found" in str(e):
            raise RuntimeError("No metadata found in database") from e
        raise

    if all_meta.empty:
        raise RuntimeError("No metadata found in database")

    sorted_meta = all_meta.sort_values(
        ["date", "id"],
        ascending=[False, False],
    )
    if len(sorted_meta) > 1:
        latest_date_id = tuple(sorted_meta.iloc[0][["date", "id"]].tolist())
        logger.info(
            f"""
            Multiple metadata rows present, using latest date and id:
            date = {latest_date_id[0]}
            id = {latest_date_id[1]}
        """
        )
    return sorted_meta.head(1)


def _flush_data(
    con: Connection,
    sql_file_name: str,
    data: list[dict],
    schema_name: str,
    table_name: str,
) -> None:
    """Transform list of dictionaries and merge into database table.

    Normalizes JSON data to DataFrame, standardizes column names,
    validates against schema, deduplicates on merge keys, and
    executes SQL merge statement.

    Args:
        con: SQLAlchemy database connection.
        sql_file_name: Name of SQL merge template file.
        data: List of dictionaries (typically from API response).
        schema_name: Target database schema (e.g., 'bronze').
        table_name: Target database table name.
    """
    if not data:
        return
    df = pd.json_normalize(data)
    df.columns = _standard_colnames(df.columns)

    table_columns = _validate_df(
        con=con,
        schema_name=schema_name,
        table_name=table_name,
        df=df,
    )

    # Filter DataFrame to only include required columns
    df = df[table_columns]

    # drop duplicate rows on the merge key to avoid ON CONFLICT errors
    if "id" in df.columns and "date_modified" in df.columns:
        df = df.drop_duplicates(subset=["id", "date_modified"])

    _execute_sql_merge(
        con=con,
        sql_file_name=sql_file_name,
        df=df,
    )
    data.clear()


def _crawl_feed_pages(
    start_url: str,
    con: Connection,
    last_modified: datetime | None = None,
    etag: str | None = None,
    batch_pages: int = 500,
    timeout: int = 60,
) -> None:
    """Crawl paginated feed API and ingest all feed pages.

    Fetches pages from the feed API, following pagination links,
    and flushes batches of metadata and items to the database.
    Uses conditional request headers (If-Modified-Since,
    If-None-Match) for caching.

    Args:
        start_url: Initial feed API URL to fetch from.
        con: SQLAlchemy database connection.
        last_modified: Last-modified datetime for
            conditional requests. Defaults to None.
        etag: Entity tag for conditional requests. Defaults
            to None.
        batch_pages: Number of pages to fetch before flushing to
            database. Defaults to 500.
        timeout: Request timeout in seconds. Defaults to 60.
    """
    n_pages = 0
    url = start_url
    metadata_all = []
    items_all = []

    def _flush_metadata(con, data):
        _flush_data(
            con=con,
            sql_file_name="merge_feed_page_metadata.sql",
            data=data,
            schema_name="bronze",
            table_name="feed_page_metadata",
        )

    def _flush_items(con, data):
        _flush_data(
            con=con,
            sql_file_name="merge_feed_pages_and_items.sql",
            data=data,
            schema_name="bronze",
            table_name="feed_pages_and_items",
        )

    try:
        while True:
            response = _fetch_feed_url(
                url=url,
                last_modified=last_modified if n_pages == 0 else None,
                etag=etag if n_pages == 0 else None,
                timeout=timeout,
            )

            if n_pages == 0 and response.status_code == 304:
                logger.info(
                    """
                    Feed unchanged since last run (304 Not Modified).
                    Nothing to ingest.
                """
                )
                return None
            n_pages += 1

            payload = response.json()
            items_json = payload.pop("items", None)
            for col in ["date", "etag", "last-modified"]:
                payload[col] = response.headers.get(col)

            metadata_all.append(payload)
            items_all.extend(items_json)

            if batch_pages and (n_pages % batch_pages == 0):
                with con.begin_nested():
                    _flush_items(con, items_all)
                    _flush_metadata(con, metadata_all)

                logger.info(f"Ingested {n_pages} feed pages so far...")
                metadata_all.clear()
                items_all.clear()

            next_feed_page_url = payload.get("next_url")
            if next_feed_page_url:
                url = urljoin(API_BASE_URL, next_feed_page_url)
            else:
                break
    finally:
        # ensure remaining data is flushed even if an exception occurs
        with con.begin_nested():
            if len(items_all) > 0:
                _flush_items(con, items_all)
            if len(metadata_all) > 0:
                _flush_metadata(con, metadata_all)

    logger.info(f"{n_pages} new feed pages ingested in total.")


def ingest_feed_pages(
    con: Connection,
    batch_pages: int = 500,
    timeout: int = 60,
) -> None:
    """Main entry point for feed pages ingestion.

    Retrieves the last ingested feed URL and metadata from the database,
    then crawls the feed API starting from that point (or from the
    default feed URL if no previous data exists).

    Args:
        con: SQLAlchemy database connection.
        batch_pages: Number of pages per batch before flush.
            Defaults to 500.
        timeout: Request timeout in seconds. Defaults to 60.
    """
    default_start_url = urljoin(API_BASE_URL, FEED_PAGE_URL)
    last_fetched_feed_url = None
    last_modified = None
    etag = None

    try:
        head_metadata = latest_metadata_from_db(con=con)
        last_fetched_feed_url = head_metadata.iloc[0].get("feed_url")
        if last_fetched_feed_url:
            last_modified = head_metadata.iloc[0].get("last_modified")
            etag = head_metadata.iloc[0].get("etag")
    except RuntimeError as e:
        logger.info(
            f"No head metadata available; starting from default feed URL. Reason: {e}"
        )
    except SQLAlchemyError as e:
        logger.exception(f"Database error: {e}. Aborting ingest.")
        raise

    start_url = (
        urljoin(API_BASE_URL, last_fetched_feed_url)
        if last_fetched_feed_url
        else default_start_url
    )
    return _crawl_feed_pages(
        start_url=start_url,
        con=con,
        last_modified=last_modified,
        etag=etag,
        batch_pages=batch_pages,
        timeout=timeout,
    )


########################### FEED ENTRIES ############################
def _get_already_ingested_entries(con: Connection) -> set[tuple]:
    """Return set of (uuid, sist_endret) tuples already in the database.

    Queries the feed_entries_and_ad_content table to get all previously
    ingested entries (uuid, last-modified pairs). Allows skipping
    duplicate fetches when the entry hasn't been updated on the API.

    Args:
        con: SQLAlchemy database connection.

    Returns:
        set[tuple]: Set of (uuid, sist_endret) tuples for all
            ingested entries. Returns empty set if query fails.
    """
    try:
        df = pd.read_sql_query(
            sql="""
                SELECT uuid, sist_endret
                FROM bronze.feed_entries_and_ad_content
            """,
            con=con,
        )
        already_ingested = set(
            zip(df["uuid"].astype(str), pd.to_datetime(df["sist_endret"]))
        )
        logger.info(f"Already ingested {len(already_ingested)} unique entries")
        return already_ingested
    except Exception as e:
        logger.warning(f"Could not read already-ingested entries: {e}. Will fetch all.")
        return set()


def list_active_entry_urls(
    con: Connection,
) -> list[dict]:
    """Return list of dicts with for active entries.

    Queries the feed_pages_and_items table to find all active feed entries
    (status='ACTIVE'), returning the most recent version of each entry UUID.

    Args:
        con: SQLAlchemy database connection.

    Returns:
        list[dict]: List of dictionaries with keys:
            - url: Relative URL path to the feed entry
            - uuid: UUID of the entry
            - sist_endret: Last-modified timestamp

    Raises:
        RuntimeError: If no active entry URLs are found.
    """
    df = pd.read_sql_query(
        sql=text(_read_sql("select_active_entry_metadata.sql")), con=con
    )
    if df.empty:
        raise RuntimeError("No active entry urls found in database.")
    entries = df.to_dict(orient="records")
    logger.info(f"Found {len(entries)} active entry URLs")
    return entries


def filter_entries_to_fetch(
    con: Connection,
    active_entry_metadata: list[dict],
) -> list[dict]:
    """Filter active entries to only those that need fetching (new or updated).

    Skips entries that have already been ingested with the same sist_endret
    timestamp. Reduces API calls by only fetching new or modified entries.

    Args:
        con: SQLAlchemy database connection.
        active_entry_metadata: List of entry metadata dicts from
            list_active_entry_urls().

    Returns:
        list[dict]: Filtered subset of active_entry_metadata containing only
            entries that need to be fetched (new or with updated timestamps).

    Raises:
        Exception: If database query for already-ingested entries fails.
    """
    already_ingested = _get_already_ingested_entries(con)

    entries_to_fetch = []
    duplicates_skipped = 0

    for entry in active_entry_metadata:
        entry_key = (
            str(entry["uuid"]),
            pd.to_datetime(entry["sist_endret"]),
        )
        if entry_key not in already_ingested:
            entries_to_fetch.append(entry)
        else:
            duplicates_skipped += 1

    logger.info(
        f"Skipping {duplicates_skipped} already-ingested entries, "
        f"fetching {len(entries_to_fetch)} new/updated entries"
    )
    return entries_to_fetch


def ingest_feed_entries(
    con: Connection,
    batch_entries: int = 1000,
    timeout: int = 60,
) -> None:
    """Fetch and ingest individual feed entries from active URLs.

    Retrieves active entry URLs from the database, filters to only those that
    need fetching (new or updated), then fetches and ingests each entry's full
    data from the API in configurable batches. Skips entries already ingested
    with the same sist_endret timestamp to reduce API calls.

    Args:
        con: SQLAlchemy database connection.
        batch_entries: Number of entries per batch before flush to database.
            Defaults to 1000.
        timeout: Request timeout in seconds for each API call.
            Defaults to 60.
    """
    active_entry_metadata = list_active_entry_urls(con)
    entries_to_fetch = filter_entries_to_fetch(con, active_entry_metadata)

    n_entries_skipped = 0
    n_entries_ingested = 0
    n_entries_errors = 0

    entries_all = []
    total_entries = len(entries_to_fetch)

    def _flush_entries(con, data):
        _flush_data(
            con=con,
            sql_file_name="merge_feed_entries_and_ad_content.sql",
            data=data,
            schema_name="bronze",
            table_name="feed_entries_and_ad_content",
        )

    logger.info(f"Feed pages contain {total_entries} active feed entries.")

    for entry_meta in entries_to_fetch:
        entry_url = urljoin(API_BASE_URL, entry_meta["url"])
        try:
            response = _fetch_feed_url(
                url=entry_url,
                timeout=timeout,
            )
        except Exception as e:
            logger.warning(e)
            n_entries_errors += 1
            continue

        response_json = response.json()
        response_json["date"] = response.headers.get("date")

        if response_json.get("status") != "ACTIVE":
            n_entries_skipped += 1
            continue

        if "ad_content" in response_json:
            response_json["ad_content"].pop("contactList", None)

        n_entries_ingested += 1
        entries_all.append(response_json)

        if batch_entries and (n_entries_ingested % batch_entries == 0):
            with con.begin_nested():
                _flush_entries(con, entries_all)
            logger.info(f"Ingested {n_entries_ingested} feed entries so far...")
            entries_all.clear()
    # ensure remaining data is flushed even if an exception occurs
    with con.begin_nested():
        if len(entries_all) > 0:
            _flush_entries(con, entries_all)

    logger.info(
        f"""In total:
        {n_entries_ingested} new feed entries ingested,
        {n_entries_skipped} feed entries skipped
        {n_entries_errors} errors on request
    """
    )
