from sqlalchemy.engine import Connection

from job_skill_demand.functions.database import _execute_stored_sql


def aggregate_counts_by_day(con: Connection) -> None:
    """Aggregate flow and stock metrics by day.

    Populates gold.counts_by_day with total job postings and positions
    published each day (flow) and active job postings and vacant positions
    on each day (stock).

    Args:
        con: SQLAlchemy database connection with execute permissions.

    Returns:
        None. Aggregation results written to gold.counts_by_day.
    """
    _execute_stored_sql(con=con, sql_file_name="counts_by_day.sql")


def aggregate_counts_by_region_day(con: Connection) -> None:
    """Aggregate flow and stock metrics by day and county.

    Populates gold.counts_by_region_day with flow and stock metrics
    grouped by day and county.

    Args:
        con: SQLAlchemy database connection with execute permissions.

    Returns:
        None. Aggregation results written to gold.counts_by_region_day.
    """
    _execute_stored_sql(con=con, sql_file_name="counts_by_region_day.sql")


def aggregate_keyword_occurrences(con: Connection) -> None:
    """Aggregate keyword occurrences by day (flow + stock).

    Populates gold.keyword_occurrences_by_day with counts of postings
    that mention AI terms, cloud platforms, or tools/skills in title or
    description. Includes both flow (published that day) and stock
    (active that day) metrics.

    Args:
        con: SQLAlchemy database connection with execute permissions.

    Returns:
        None. Aggregation results written to gold.keyword_occurrences_by_day.
    """
    _execute_stored_sql(con=con, sql_file_name="keyword_occurrences_by_day.sql")


def aggregate_daily_counts(con: Connection) -> None:
    """Aggregate daily job posting and position counts (legacy entry point).

    Calls aggregate_counts_by_day for backward compatibility with the DAG.
    """
    aggregate_counts_by_day(con=con)


def aggregate_by_region(con: Connection) -> None:
    """Aggregate job market analytics by region (legacy entry point).

    Calls aggregate_counts_by_region_day for backward compatibility with the DAG.
    """
    aggregate_counts_by_region_day(con=con)


def aggregate_active_counts(con: Connection) -> None:
    """Aggregate keyword occurrences by day (legacy entry point).

    Calls aggregate_keyword_occurrences for backward compatibility with the DAG.
    Counts by day and region are populated by aggregate_daily_counts and
    aggregate_by_region.
    """
    aggregate_keyword_occurrences(con=con)
