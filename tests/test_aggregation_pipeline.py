"""Tests for aggregation pipeline."""

from unittest.mock import patch, MagicMock

from job_skill_demand.pipeline.aggregation import (
    _aggregate_keyword_occurrences,
    aggregate_active_counts,
    aggregate_by_region,
    aggregate_daily_counts,
)


@patch("job_skill_demand.pipeline.aggregation._execute_stored_sql")
def test_aggregate_by_region_calls_execute_stored_sql(mock_execute):
    con = MagicMock()

    aggregate_by_region(con)

    mock_execute.assert_called_once_with(con=con, sql_file_name="counts_by_region.sql")


@patch("job_skill_demand.pipeline.aggregation._execute_stored_sql")
def test_aggregate_daily_counts_calls_execute_stored_sql(mock_execute):
    con = MagicMock()

    aggregate_daily_counts(con)

    mock_execute.assert_called_once_with(con=con, sql_file_name="aggregated_counts.sql")


@patch("job_skill_demand.pipeline.aggregation._execute_stored_sql")
def test_aggregate_active_counts_calls_execute_stored_sql(mock_execute):
    con = MagicMock()

    aggregate_active_counts(con)

    assert mock_execute.call_count == 3
    mock_execute.assert_any_call(con=con, sql_file_name="active_counts_by_month.sql")
    mock_execute.assert_any_call(
        con=con, sql_file_name="active_counts_by_region_month.sql"
    )
    mock_execute.assert_any_call(
        con=con, sql_file_name="keyword_occurrences_by_month.sql"
    )


@patch("job_skill_demand.pipeline.aggregation._execute_stored_sql")
def test_aggregate_keyword_occurrences_calls_execute_stored_sql(mock_execute):
    con = MagicMock()

    _aggregate_keyword_occurrences(con)

    mock_execute.assert_called_once_with(
        con=con, sql_file_name="keyword_occurrences_by_month.sql"
    )
