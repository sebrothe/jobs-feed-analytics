import logging
from importlib import resources
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)


def bootstrap_database(con: Connection) -> None:
    """Initialize database schemas and create tables from SQL DDL files.

    Creates bronze, silver, and gold database schemas if they don't exist,
    then executes all SQL DDL files from the corresponding schema packages
    to create tables with their proper structure.

    Args:
        con: SQLAlchemy database connection.

    Raises:
        RuntimeError: If any DDL file execution fails.
    """
    base_pkg = "job_skill_demand.schema"
    layers = ("bronze", "silver", "gold")

    for layer in layers:
        con.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{layer}"'))

        for ddl in resources.files(f"{base_pkg}.{layer}").iterdir():
            if ddl.is_file() and ddl.name.endswith(".sql"):
                table_name = Path(ddl.name).stem
                sql = ddl.read_text(encoding="utf-8")
                try:
                    con.execute(text(sql))
                    logger.info(f"Executed DDL file '{table_name}' in layer '{layer}'")
                except SQLAlchemyError as e:
                    raise RuntimeError(
                        f"Failed executing DDL file '{table_name}' in layer '{layer}'"
                    ) from e
