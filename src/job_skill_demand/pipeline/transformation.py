import pandas as pd
from sqlalchemy.engine import Connection
import logging

from job_skill_demand.functions.database import (
    _execute_stored_sql,
    _execute_sql_merge,
)
from job_skill_demand.functions.transform import _create_dim_table_from_semistructured

logger = logging.getLogger(__name__)


def _extract_dimension_tables(con: Connection, df: pd.DataFrame) -> None:
    """Extract and upsert silver dimension tables from semistructured feed data.

    Uses `_create_dim_table_from_semistructured` to unnest nested JSON columns into
    pandas DataFrames, then registers those DataFrames as temporary tables and
    executes merge SQL templates via `_execute_sql_merge` to upsert into the
    silver dimension tables.
    """
    silver_keys = ["uuid", "sist_endret"]

    nested_to_sql = {
        "ad_content_work_locations": ("work_locations_merge.sql", ["uuid"]),
        "ad_content_occupation_categories": ("occupations_merge.sql", ["uuid"]),
        "ad_content_category_list": ("categories_merge.sql", ["uuid", "category_type"]),
    }

    missing = [c for c in nested_to_sql if c not in df.columns]
    if missing:
        raise ValueError(f"Missing nested columns in bronze data: {missing}")

    for nest, (sql_file, dedup_keys) in nested_to_sql.items():
        dim_df = _create_dim_table_from_semistructured(
            df=df,
            nest=nest,
            keys=silver_keys,
        )

        # Only drop duplicates on keys that actually exist in the
        # dimension DataFrame to avoid KeyErrors in tests or when
        # upstream JSON is missing some fields.
        existing_keys = [k for k in dedup_keys if k in dim_df.columns]
        if existing_keys:
            dim_df = dim_df.drop_duplicates(subset=existing_keys, keep="first")

        _execute_sql_merge(
            con=con,
            sql_file_name=sql_file,
            df=dim_df,
        )


def bronze_to_silver(con: Connection) -> None:
    """Transform bronze feed data into the silver schema.

    The pipeline has two main phases:\n
    1. Populate `silver.feed_entries` from `bronze.feed_entries_and_ad_content`
       by executing the stored SQL in `feed_entries.sql`.\n
    2. Read the bronze feed table for nested JSON columns, and call\n
       `_extract_dimension_tables` to unnest and upsert the silver\n
       dimension tables using temp tables and merge SQL templates.
    """
    schema_name = "bronze"
    table_name = "feed_entries_and_ad_content"

    _execute_stored_sql(
        con=con, sql_file_name="populate_feed_entry_inactive_events.sql"
    )
    _execute_stored_sql(con=con, sql_file_name="feed_entries.sql")

    df = pd.read_sql_table(table_name, con=con, schema=schema_name)
    if df.empty:
        raise RuntimeError("No ingested entries found.")

    logger.info(f"Bronze table contains {len(df)} entries before filtering.")

    # Keep only latest ACTIVE version per uuid, to mirror silver.feed_entries
    df = df[df["status"] == "ACTIVE"].copy()
    if df.empty:
        raise RuntimeError("No ACTIVE entries found in bronze feed.")

    df = df.sort_values(["uuid", "sist_endret"], ascending=[True, False])
    df = df.drop_duplicates(subset=["uuid"], keep="first")

    logger.info(f"Using {len(df)} latest ACTIVE entries for dimension tables.")

    _extract_dimension_tables(con=con, df=df)
