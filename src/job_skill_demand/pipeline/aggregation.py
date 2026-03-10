from sqlalchemy.engine import Connection

from job_skill_demand.functions.database import _execute_stored_sql


def aggregate_by_region(con: Connection):
    """Aggregate job market analytics by geographic region.

    Executes SQL aggregation query to compute job counts, skill demand, and
    other analytics grouped by region. Results are stored in gold schema tables
    for reporting and visualization.

    Args:
        con: SQLAlchemy database connection with execute permissions.

    Returns:
        None. Aggregation results written to gold schema tables.

    Raises:
        Exception: If SQL execution fails or gold schema is not initialized.
    """
    _execute_stored_sql(con=con, sql_file_name="counts_by_region.sql")
