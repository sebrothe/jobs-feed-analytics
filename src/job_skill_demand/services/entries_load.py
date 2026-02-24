import pandas as pd
import duckdb
import logging

from job_skill_demand.functions.db import _read_db_table, _insert_df
from job_skill_demand.functions.transform import _create_dim_table_from_semistructured

BRONZE_TABLE_ENTRIES = "bronze.feed_entries_and_ad_content"

logger = logging.getLogger(__name__)


# def pivot_categories_table(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
#     categories_df = df[keys].set_index(keys)
#     for category in df["category_type"].unique():
#         category_filter = df["category_type"] == category
#         add_category = (
#             df[category_filter].drop(columns=["category_type"]).set_index(keys)
#         )
#         add_category.columns = [f"{category}_{col}" for col in add_category.columns]
#         categories_df = categories_df.merge(add_category, on=keys, how="left")
#     return categories_df


def filter_bronze_table(df: pd.DataFrame) -> pd.DataFrame:
    active_df = df.filter(df["status"] == "ACTIVE")
    n_inactives = len(df) - len(active_df)

    latest_df = df.sort_values("sist_endret", ascending=False).drop_duplicates(
        subset=["uuid"], keep="first", ignore_index=True
    )
    n_duplicates = len(active_df) - len(latest_df)

    logger.info(
        f"Filtered out {n_inactives} inactive entries and then {n_duplicates} duplicate entries from bronze feed entries for the silver state."
    )

    return latest_df


def extract_dimension_tables(con: duckdb.DuckDBPyConnection, df: pd.DataFrame):
    silver_keys = ["uuid", "sist_endret"]

    for nest, table in [
        ("work_locations", "silver.work_locations"),
        ("occupation_categories", "silver.occupations"),
        ("category_list", "silver.categories"),
    ]:
        dim_df = _create_dim_table_from_semistructured(
            df=df,
            nest=nest,
            keys=silver_keys,
        )

        _insert_df(
            con=con,
            df=dim_df,
            table=table,
            full_refresh=True,
        )

    _insert_df(
        con=con,
        df=df,
        table="silver.feed_entries",
        full_refresh=True,
    )


def bronze_to_silver(con: duckdb.DuckDBPyConnection):
    df = _read_db_table(con=con, table=BRONZE_TABLE_ENTRIES)
    df_filtered = filter_bronze_table(df=df)
    extract_dimension_tables(con=con, df=df_filtered)
