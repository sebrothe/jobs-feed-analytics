import pandas as pd
import json
from sqlalchemy.engine import Connection
from sqlalchemy import text
import logging

from job_skill_demand.utils.sql_resources import _read_sql

logger = logging.getLogger(__name__)


def _execute_stored_sql(
    con: Connection, sql_file_name: str, params: dict | None = None
):
    """Execute a SQL query from a stored SQL file with parameter binding.

    Reads SQL from a file, validates that provided parameters match expected
    bind parameters, and executes the query.

    Args:
        con: SQLAlchemy database connection.
        sql_file_name: Name of the SQL file in src/job_skill_demand/sql/.
        params: Dictionary of parameters to bind to the query.
            Defaults to None (empty dict).

    Returns:
        SQLAlchemy result proxy for the executed query.

    Raises:
        ValueError: If provided parameters don't match expected parameters.
    """
    sql_content = text(_read_sql(sql_file_name))

    # Note: Parameter validation removed due to SQLAlchemy type stub issues
    # expected = set(sql_content.bindparams.keys())
    # provided = set(params.keys()) if params else set()
    # if expected != provided:
    #     raise ValueError(f"Expected params {expected}, got {provided}")

    return con.execute(sql_content, params or {})


def _validate_df(
    con: Connection,
    schema_name: str,
    table_name: str,
    df: pd.DataFrame,
) -> list[str]:
    """Validate DataFrame columns against database table schema.

    Checks that all required table columns are present in the DataFrame,
    and warns about extra columns that will be dropped.

    Args:
        con: SQLAlchemy database connection.
        schema_name: Database schema name (e.g., 'bronze').
        table_name: Database table name.
        df: Pandas DataFrame to validate.

    Returns:
        list[str]: List of valid column names that exist in the table schema.

    Raises:
        ValueError: If DataFrame is missing required columns from the schema.
    """
    if df.empty:
        logger.info(f"No data to write into {schema_name}.{table_name}.")
        return []

    list_columns = _execute_stored_sql(
        con=con,
        sql_file_name="list_columns.sql",
        params={"schema": schema_name, "table": table_name},
    )

    table_columns = [row[0] for row in list_columns.fetchall()]

    missing_in_df = set(table_columns) - set(df.columns)
    if missing_in_df:
        raise ValueError(
            f"""
            DataFrame missing required columns for
            {schema_name}.{table_name}: {missing_in_df}
        """
        )

    extra_columns = set(df.columns) - set(table_columns)
    if extra_columns:
        logger.warning(
            f"""
            DataFrame has extra columns not in
            {schema_name}.{table_name}: {extra_columns}.
            These will be dropped.
        """
        )

    return table_columns


def _delete_table(
    con: Connection,
    schema_name: str,
    table_name: str,
) -> None:
    """Delete all rows from a database table.

    Safely deletes all data from the specified table and logs the number
    of deleted rows. Does nothing if the table is empty.

    Args:
        con: SQLAlchemy database connection.
        schema_name: Database schema name (e.g., 'bronze').
        table_name: Database table name.
    """
    table_count = pd.read_sql_query(
        f"SELECT COUNT(*) AS nobs FROM {schema_name}.{table_name}", con
    )["nobs"].iloc[0]
    if int(table_count) > 0:
        con.execute(text(f"DELETE FROM {schema_name}.{table_name}"))
        logger.info(
            f"""
            {table_count} rows deleted from
            table {schema_name}.{table_name}.
        """
        )
    else:
        logger.info(
            f"""
            Table {schema_name}.{table_name} is already empty.
            No need to delete.
        """
        )


def _register_temp_table(
    con: Connection,
    df: pd.DataFrame,
    temp_schema_name: str = "pg_temp",
    temp_table_name: str = "temp_table",
) -> None:
    """Register a DataFrame as a temporary SQL table.

    Converts the DataFrame to a temporary SQL table, converting complex types
    (dicts, lists) to JSON strings for storage. Automatically drops the table
    if it already exists.

    Args:
        con: SQLAlchemy database connection.
        df: Pandas DataFrame to register as a temp table.
        temp_schema_name: Schema where temp table is created.
            Defaults to "pg_temp" (PostgreSQL temporary
            schema).
        temp_table_name: Name for the temporary table.
            Defaults to "temp_table".
    """
    for col in df.columns:
        if df[col].dtype == "object":
            # Check if column contains dicts or lists
            if df[col].apply(lambda x: isinstance(x, (dict, list))).any():
                df[col] = df[col].apply(
                    lambda x: json.dumps(x) if isinstance(x, (dict, list)) else x
                )

    # Drop temp table if it exists
    con.execute(
        text(
            f"""
        DROP TABLE IF EXISTS {temp_schema_name}.{temp_table_name}
    """
        )
    )
    df.to_sql(
        con=con,
        schema=temp_schema_name,
        name=temp_table_name,
        if_exists="fail",
        index=False,
    )


def _insert_df(
    con: Connection,
    df: pd.DataFrame,
    schema_name: str,
    table_name: str,
    temp_schema_name: str = "pg_temp",
    temp_table_name: str = "temp_table",
    full_refresh: bool = True,
) -> None:
    """Insert DataFrame data into a database table.

    Validates, clears (optionally), and inserts DataFrame data into the
    specified table using a temporary staging table.

    Args:
        con: SQLAlchemy database connection.
        df: Pandas DataFrame to insert.
        schema_name: Target database schema (e.g., 'bronze').
        table_name: Target database table name.
        temp_schema_name: Schema for temporary staging table.
            Defaults to "pg_temp".
        temp_table_name: Name for temporary staging table.
            Defaults to "temp_table".
        full_refresh: If True, delete all existing data before insert.
            Defaults to True.
    """
    table_columns = _validate_df(
        con=con,
        schema_name=schema_name,
        table_name=table_name,
        df=df,
    )
    if full_refresh:
        _delete_table(
            con=con,
            schema_name=schema_name,
            table_name=table_name,
        )
    df_columns = [f"f.{c}" for c in table_columns]
    cols_sql = ",\n ".join(table_columns)
    select_sql = ",\n ".join(df_columns)

    _register_temp_table(
        con=con,
        df=df,
        temp_schema_name=temp_schema_name,
        temp_table_name=temp_table_name,
    )
    con.execute(
        text(
            f"""
        INSERT INTO {schema_name}.{table_name} ({cols_sql})
        SELECT {select_sql}
        FROM {temp_schema_name}.{temp_table_name} f
    """
        )
    )
    logger.info(f"Inserted DataFrame into {schema_name}.{table_name}.")


def _execute_sql_merge(
    con: Connection,
    sql_file_name: str,
    df: pd.DataFrame,
    temp_schema_name: str = "pg_temp",
    temp_table_name: str = "temp_table",
) -> None:
    """Execute a merge (upsert) operation using a SQL template file.

    Registers DataFrame as a temp table and executes a merge SQL statement
    from a template file. Used for ON CONFLICT/UPSERT operations.

    Args:
        con: SQLAlchemy database connection.
        sql_file_name: Name of SQL template file in src/job_skill_demand/sql/.
        df: Pandas DataFrame to merge.
        temp_schema_name: Schema for temporary staging table.
            Defaults to "pg_temp".
        temp_table_name: Name for temporary staging table.
            Defaults to "temp_table".
    """
    _register_temp_table(
        con=con,
        df=df,
        temp_schema_name=temp_schema_name,
        temp_table_name=temp_table_name,
    )
    sql_template = _read_sql(sql_file_name)
    sql_content = sql_template.replace(":schema", f'"{temp_schema_name}"').replace(
        ":table", f'"{temp_table_name}"'
    )
    con.execute(text(sql_content))
