import pandas as pd
from sqlalchemy.engine import Connection
import logging

from job_skill_demand.functions.database import _insert_df
from job_skill_demand.functions.transform import _create_dim_table_from_semistructured

logger = logging.getLogger(__name__)

# Map bronze feed_entries_and_ad_content column names to silver.feed_entries schema.
# Nested columns (work_locations, occupation_categories, category_list) are in
# dimension tables; only flat ad_content and entry fields go to feed_entries.
BRONZE_TO_SILVER_FEED_ENTRIES = {
    "uuid": "uuid",
    "sist_endret": "sist_endret",
    "status": "status",
    "date": "_fetched_at",
    "ad_content_published": "published",
    "ad_content_expires": "expires",
    "ad_content_updated": "updated",
    "ad_content_title": "title",
    "ad_content_description": "description",
    "ad_content_sourceurl": "sourceurl",
    "ad_content_source": "source",
    "ad_content_application_url": "application_url",
    "ad_content_application_due": "application_due",
    "ad_content_jobtitle": "jobtitle",
    "ad_content_link": "link",
    "ad_content_employer_homepage": "employer_homepage",
    "ad_content_employer_orgnr": "employer_orgnr",
    "ad_content_employer_description": "employer_description",
    "ad_content_employer_name": "employer_name",
    "ad_content_engagementtype": "engagementtype",
    "ad_content_extent": "extent",
    "ad_content_starttime": "starttime",
    "ad_content_positioncount": "positioncount",
    "ad_content_sector": "sector",
}

# Silver.feed_entries column order (must match schema for insert).
SILVER_FEED_ENTRIES_COLUMNS = list(BRONZE_TO_SILVER_FEED_ENTRIES.values())


def _map_to_silver_feed_entries(df: pd.DataFrame) -> pd.DataFrame:
    """Map bronze feed-entry columns to silver.feed_entries schema names.

    Renames and selects columns so the result matches silver.feed_entries.
    Columns not in the mapping are dropped (e.g. nested semistructured columns).
    Missing silver columns are added as NaN so the table insert has all columns.
    """
    rename = {b: s for b, s in BRONZE_TO_SILVER_FEED_ENTRIES.items() if b in df.columns}
    missing_bronze = set(BRONZE_TO_SILVER_FEED_ENTRIES) - set(df.columns)
    if missing_bronze:
        logger.warning(
            "Bronze dataframe missing columns for silver.feed_entries mapping: %s",
            missing_bronze,
        )
    out = df.rename(columns=rename)
    out = out.reindex(columns=SILVER_FEED_ENTRIES_COLUMNS)
    return out


def filter_bronze_table(df: pd.DataFrame) -> pd.DataFrame:
    """Filter bronze feed entries to active status with latest timestamp
    per entry.

    Removes inactive entries and keeps only the most recent version of each
    entry (identified by uuid). Logs counts of removed entries for monitoring.

    Args:
        df: DataFrame with bronze feed entries containing 'status', 'uuid', and
            'sist_endret' columns.

    Returns:
        pd.DataFrame: Filtered DataFrame containing only active entries with
            latest timestamp per uuid.

    Examples:
        >>> df = pd.DataFrame({
        ...     'uuid': ['a', 'a', 'b'],
        ...     'status': ['ACTIVE', 'ACTIVE', 'INACTIVE'],
        ...     'sist_endret': pd.to_datetime(['2026-03-01', '2026-03-02', '2026-03-01'])
        ... })
        >>> result = filter_bronze_table(df)
        >>> len(result)
        1  # Only entry 'a' with latest timestamp, entry 'b' filtered out
    """
    active_filter = df["status"] == "ACTIVE"
    active_df = df.loc[active_filter].copy()
    n_inactives = len(df) - len(active_df)

    active_df["sist_endret"] = pd.to_datetime(active_df["sist_endret"])
    latest_df = active_df.sort_values("sist_endret", ascending=False).drop_duplicates(
        subset=["uuid"], keep="first", ignore_index=True
    )
    n_duplicates = len(active_df) - len(latest_df)

    logger.info(
        f"""
        Filtered out {n_inactives} inactive entries and then {n_duplicates}
        duplicate entries from bronze feed entries for the silver state.
    """
    )

    return latest_df


def extract_dimension_tables(con: Connection, df: pd.DataFrame):
    """Extract and insert dimension tables from normalized feed entries.

    Creates separate dimension tables for nested/semistructured data
    (work_locations, occupations, categories) and normalizes the main feed
    entries table. Enables STAR schema analytics on job posting data.

    Args:
        con: SQLAlchemy database connection with write permissions to
            silver schema.
        df: Filtered bronze DataFrame containing feed entries with
            semistructured columns.

    Returns:
        None. Data is inserted directly to silver schema tables.

    Raises:
        Exception: If insertion to dimension or fact tables fails.

    Examples:
        Creates tables:
        - silver.work_locations (uuid, sist_endret, location info)
        - silver.occupations (uuid, sist_endret, job category info)
        - silver.categories (uuid, sist_endret, additional categories)
        - silver.feed_entries (normalized main table)
    """
    schema_name = "silver"
    silver_keys = ["uuid", "sist_endret"]

    nested_columns = [
        "ad_content_work_locations",
        "ad_content_occupation_categories",
        "ad_content_category_list",
    ]

    table_names = [
        "work_locations",
        "occupations",
        "categories",
    ]

    missing = [c for c in nested_columns if c not in df.columns]
    if missing:
        raise ValueError(f"Missing nested columns in bronze data: {missing}")

    for nest, table_name in set(zip(nested_columns, table_names)):
        dim_df = _create_dim_table_from_semistructured(
            df=df,
            nest=nest,
            keys=silver_keys,
        )

        _insert_df(
            con=con,
            df=dim_df,
            schema_name=schema_name,
            table_name=table_name,
            full_refresh=True,
        )

    feed_entries_df = _map_to_silver_feed_entries(df)
    _insert_df(
        con=con,
        df=feed_entries_df,
        schema_name=schema_name,
        table_name="feed_entries",
        full_refresh=True,
    )


def bronze_to_silver(con: Connection):
    """Transform and denormalize bronze feed data into silver schema.

    Orchestrates the transformation pipeline:
    1. Reads all bronze feed entries and ad content
    2. Filters to active entries with latest timestamps
    3. Extracts dimension tables for analytics

    This is the entry point for transforming raw ingested data into a
    normalized form suitable for analysis and reporting.

    Args:
        con: SQLAlchemy database connection with read access to bronze
            schema and write access to silver schema.

    Returns:
        None. Data is transformed in-place to silver schema.

    Raises:
        Exception: If read/write operations on database fail.
    """
    schema_name = "bronze"
    table_name = "feed_entries_and_ad_content"
    df = pd.read_sql_table(table_name, con=con, schema=schema_name)
    if df.empty:
        raise RuntimeError("No ingested entries found.")
    else:
        logger.info(f"Bronze table contains {len(df)} entries.")
    df_filtered = filter_bronze_table(df=df)
    extract_dimension_tables(con=con, df=df_filtered)
