from sqlalchemy.engine import Connection

from job_skill_demand.functions.database import _execute_stored_sql


def aggregate_by_region(con: Connection) -> None:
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


def aggregate_active_counts(con: Connection) -> None:
    """Aggregate active job postings and vacant positions by month (stock metrics).

    Populates gold.active_counts_by_month and gold.active_counts_by_region_month
    with counts of postings that were active during each month (published before
    end of month and not yet expired at start of month). Also populates
    gold.keyword_occurrences_by_month with keyword counts in job descriptions.

    Args:
        con: SQLAlchemy database connection with execute permissions.

    Returns:
        None. Aggregation results written to gold schema tables.
    """
    _execute_stored_sql(con=con, sql_file_name="active_counts_by_month.sql")
    _execute_stored_sql(con=con, sql_file_name="active_counts_by_region_month.sql")
    _aggregate_keyword_occurrences(con=con)


def _aggregate_keyword_occurrences(con: Connection) -> None:
    """Aggregate keyword occurrences in job descriptions by month (stock metrics).

    Populates gold.keyword_occurrences_by_month with counts of active postings
    that mention AI terms (AI, KI, Kunstig intelligens), cloud platforms
    (Databricks, Azure, AWS, GCP, Snowflake), or tools/skills (dbt, SQL, Python,
    ETL, ELT) in title or description.

    Args:
        con: SQLAlchemy database connection with execute permissions.

    Returns:
        None. Aggregation results written to gold.keyword_occurrences_by_month.
    """
    _execute_stored_sql(con=con, sql_file_name="keyword_occurrences_by_month.sql")


def aggregate_daily_counts(con: Connection) -> None:
    """Aggregate daily job posting and position counts.

    Populates gold.aggregated_counts with total job postings and total
    positions per published date for time-series overview and dashboards.

    Args:
        con: SQLAlchemy database connection with execute permissions.

    Returns:
        None. Aggregation results written to gold.aggregated_counts.
    """
    _execute_stored_sql(con=con, sql_file_name="aggregated_counts.sql")
