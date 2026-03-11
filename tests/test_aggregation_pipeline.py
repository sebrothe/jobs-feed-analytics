"""Tests for aggregation pipeline."""

from unittest.mock import patch, MagicMock

from job_skill_demand.pipeline.aggregation import aggregate_by_region


@patch("job_skill_demand.pipeline.aggregation._execute_stored_sql")
def test_aggregate_by_region_calls_execute_stored_sql(mock_execute):
    con = MagicMock()

    aggregate_by_region(con)

    mock_execute.assert_called_once_with(con=con, sql_file_name="counts_by_region.sql")

