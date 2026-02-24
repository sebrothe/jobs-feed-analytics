from pathlib import Path
import pandas as pd
import duckdb
from urllib.parse import urljoin
import logging

from job_skill_demand.functions.db import _execute_sql_merge, _validate_df
from job_skill_demand.functions.api import _fetch_feed_url
from job_skill_demand.functions.transform import _standard_colnames

API_BASE_URL = "https://pam-stilling-feed.nav.no"
FEED_PAGE_URL = "/api/v1/feed"
TOKEN_URL = "/api/publicToken"

SQL_MERGE_METADATA = "bronze/merge_pages_metadata.sql"
SQL_MERGE_PAGES = "bronze/merge_pages.sql"
SQL_MERGE_ENTRIES = "bronze/merge_entries.sql"

BRONZE_TABLE_METADATA = "bronze.feed_page_metadata"
BRONZE_TABLE_PAGES = "bronze.feed_pages_and_items"
BRONZE_TABLE_ENTRIES = "bronze.feed_entries_and_ad_content"

logger = logging.getLogger(__name__)


def latest_metadata_from_db(
    con: duckdb.DuckDBPyConnection, sql_folder: Path
) -> pd.DataFrame:
    sql_file = sql_folder / "bronze/select_latest_metadata.sql"
    sql_content = sql_file.read_text()
    df = con.execute(sql_content).df()
    if df.empty:
        raise RuntimeError("No metadata found in database")
    if len(df) != 1:
        raise RuntimeError(f"Expected exactly one head metadata row, got {len(df)}.")
    return df


def _flush_data(
    con: duckdb.DuckDBPyConnection,
    sql_path: Path,
    data: list[dict],
    table: str,
) -> None:
    if not data:
        return
    df = pd.json_normalize(data)
    df.columns = _standard_colnames(df.columns)
    _validate_df(con=con, table=table, df=df)
    _execute_sql_merge(con=con, sql_path=sql_path, df=df)
    data.clear()


def _crawl_feed_pages(
    start_url: str,
    con: duckdb.DuckDBPyConnection,
    sql_folder: Path,
    last_modified: str | None = None,
    etag: str | None = None,
    batch_pages: int = 500,
    timeout: int = 15,
) -> None:
    n_pages = 0
    url = start_url
    metadata_all = []
    items_all = []

    while True:
        response = _fetch_feed_url(
            url=url,
            token_url=API_BASE_URL + TOKEN_URL,
            last_modified=last_modified if n_pages == 0 else None,
            etag=etag if n_pages == 0 else None,
            timeout=timeout,
        )

        if n_pages == 0 and response.status_code == 304:
            logger.info(
                "Feed unchanged since last run (304 Not Modified). Nothing to ingest."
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
            _flush_data(
                con=con,
                sql_path=sql_folder / SQL_MERGE_METADATA,
                data=metadata_all,
                table=BRONZE_TABLE_METADATA,
            )
            _flush_data(
                con=con,
                sql_path=sql_folder / SQL_MERGE_PAGES,
                data=items_all,
                table=BRONZE_TABLE_PAGES,
            )

            logger.info(f"Ingested {n_pages} feed pages so far...")

        next_feed_page_url = payload.get("next_url")
        if next_feed_page_url:
            url = urljoin(API_BASE_URL, next_feed_page_url)
        else:
            break

    _flush_data(
        con=con,
        sql_path=sql_folder / SQL_MERGE_METADATA,
        data=metadata_all,
        table=BRONZE_TABLE_METADATA,
    )
    _flush_data(
        con=con,
        sql_path=sql_folder / SQL_MERGE_PAGES,
        data=items_all,
        table=BRONZE_TABLE_PAGES,
    )

    logger.info(f"{n_pages} new feed pages ingested in total.")


def ingest_feed_pages(
    con: duckdb.DuckDBPyConnection,
    sql_folder: Path,
    batch_pages: int = 500,
    timeout: int = 15,
) -> None:
    default_start_url = urljoin(API_BASE_URL, FEED_PAGE_URL)
    feed_page_url = None
    last_modified = None
    etag = None

    try:
        head_metadata = latest_metadata_from_db(con=con, sql_folder=sql_folder)
        feed_page_url = head_metadata.iloc[0].get("feed_page_url")
        if feed_page_url:
            last_modified = head_metadata.iloc[0].get("last_modified")
            etag = head_metadata.iloc[0].get("etag")
    except RuntimeError as e:
        logger.info(
            f"No head metadata available; starting from default feed URL. Reason: {e}"
        )
    except duckdb.Error:
        logger.exception(f"Metadata lookup failed; aborting ingest.")
        raise

    start_url = (
        urljoin(API_BASE_URL, feed_page_url) if feed_page_url else default_start_url
    )
    return _crawl_feed_pages(
        start_url=start_url,
        last_modified=last_modified,
        etag=etag,
        con=con,
        sql_folder=sql_folder,
        batch_pages=batch_pages,
        timeout=timeout,
    )


########################### FEED ENTRIES ############################
def list_active_entry_urls(
    con: duckdb.DuckDBPyConnection,
    sql_folder: Path,
) -> set[str]:
    sql_active_entry_urls = sql_folder / "bronze/select_active_urls.sql"
    sql = sql_active_entry_urls.read_text()
    df = con.execute(sql).df()
    if df.empty:
        raise RuntimeError("No active entry urls found in database.")
    return set(df["url"].dropna().astype(str))


def ingest_feed_entries(
    con: duckdb.DuckDBPyConnection,
    active_urls: set[str],
    sql_folder: Path,
    batch_pages: int = 500,
    timeout: int = 15,
) -> None:
    n_entries = 0
    entries_all = []
    total_entries = len(active_urls)
    token_url = urljoin(API_BASE_URL, TOKEN_URL)

    logger.info(f"Number of active entry urls: {total_entries}")
    for entry_url in active_urls:
        response_url = urljoin(API_BASE_URL, entry_url)
        n_entries += 1
        response = _fetch_feed_url(
            url=response_url,
            token_url=token_url,
            timeout=timeout,
        )
        response_json = response.json()
        response_json["date"] = response.headers.get("date")
        response_json.pop("contactList")
        entries_all.append(response_json)

        if batch_pages and (n_entries % batch_pages == 0):
            _flush_data(
                con=con,
                sql_path=sql_folder / SQL_MERGE_ENTRIES,
                data=entries_all,
                table=BRONZE_TABLE_ENTRIES,
            )

    _flush_data(
        con=con,
        sql_path=sql_folder / SQL_MERGE_ENTRIES,
        data=entries_all,
        table=BRONZE_TABLE_ENTRIES,
    )
