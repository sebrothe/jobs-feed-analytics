from pathlib import Path
import duckdb
import pandas as pd
import logging

logger = logging.getLogger(__name__)


def _list_table_columns(con: duckdb.DuckDBPyConnection, table: str) -> list[str]:
    rows = con.execute(f"DESCRIBE {table}").fetchall()
    table_columns = [row[0] for row in rows]
    return table_columns


def _read_db_table(con: duckdb.DuckDBPyConnection, table: str) -> pd.DataFrame:
    return con.execute(f"SELECT * FROM {table}").df()


def _validate_df(
    con: duckdb.DuckDBPyConnection,
    table: str,
    df: pd.DataFrame,
) -> list[str]:
    if df.empty:
        logger.info(f"No data to write into {table}.")
        return []

    table_columns = _list_table_columns(con=con, table=table)

    missing_in_df = set(table_columns) - set(df.columns)
    if missing_in_df:
        raise ValueError(
            f"DataFrame missing required columns for {table}: {missing_in_df}"
        )
    missing_in_table = set(df.columns) - set(table_columns)
    if missing_in_table:
        logger.warning(
            f"DataFrame has extra columns not in {table}: {missing_in_table}"
        )

    return table_columns


def _delete_table(con: duckdb.DuckDBPyConnection, table: str) -> None:
    table_count = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    if table_count > 0:
        con.execute(f"DELETE FROM {table}")
        logger.info(f"{table_count} rows deleted from table {table}.")
    else:
        logger.info(f"Table {table} is already empty. No need to delete.")


def _insert_df(
    con: duckdb.DuckDBPyConnection,
    df: pd.DataFrame,
    table: str,
    full_refresh: bool = True,
    view_name: str = "registered_df",
) -> None:
    table_columns = _validate_df(con=con, df=df, table=table)
    if full_refresh:
        _delete_table(con=con, table=table)
    df_columns = [f"f.{c}" for c in table_columns]
    cols_sql = ",\n ".join(table_columns)
    select_sql = ",\n ".join(df_columns)

    con.register(view_name, df)
    con.execute(
        f"""
        INSERT INTO {table} ({cols_sql})
        SELECT {select_sql}
        FROM {view_name} f
    """
    )
    logger.info(f"Inserted DataFrame into {table}.")


def _execute_sql_merge(
    con: duckdb.DuckDBPyConnection,
    sql_path: Path,
    df: pd.DataFrame,
    view_name: str = "registered_df",
) -> None:
    con.register(view_name, df)
    sql_path = sql_path.with_suffix(".sql")
    sql_content = sql_path.read_text()
    if sql_content.count("?") != 1:
        raise ValueError(f"Expected exactly one placeholder in SQL file {sql_path}")
    con.execute(sql_content, view_name)
    con.unregister()
    logger.info("Executed SQL merge statement.")
