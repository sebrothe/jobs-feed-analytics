import duckdb
import logging
from job_skill_demand.utils.paths import (
    _project_relative_path,
    _list_files_by_extension,
)

logger = logging.getLogger(__name__)


def bootstrap_warehouse(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        CREATE SCHEMA IF NOT EXISTS bronze;
        CREATE SCHEMA IF NOT EXISTS silver;
        CREATE SCHEMA IF NOT EXISTS gold;
        """
    )

    schema_paths = _project_relative_path("src/job_skill_demand/schema/")

    bronze_tables = _list_files_by_extension(schema_paths / "bronze", "sql")
    silver_tables = _list_files_by_extension(schema_paths / "silver", "sql")
    gold_tables = _list_files_by_extension(schema_paths / "gold", "sql")

    for table in bronze_tables | silver_tables | gold_tables:
        sql = table.read_text()
        con.execute(sql)

    logger.info("Bootstrapped DuckDB warehouse.")
