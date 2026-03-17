"""Tests for transformation pipeline (bronze -> silver)."""

from unittest.mock import patch, MagicMock

import pandas as pd
import pytest

from job_skill_demand.pipeline.transformation import (
    _extract_dimension_tables,
    bronze_to_silver,
)


class TestMapToSilverFeedEntries:
    """Legacy tests for mapping bronze feed entries to silver.feed_entries.

    The mapping is now implemented directly in SQL (see `feed_entries.sql`), so
    this class is kept only as documentation of the intended output shape.
    """


class TestExtractDimensionTables:
    def test_extract_dimension_tables_raises_on_missing_nested_columns(self, tmp_path):
        con = MagicMock()
        df = pd.DataFrame(
            {
                "uuid": ["u1"],
                "sist_endret": pd.to_datetime(["2026-03-01"]),
                # Missing expected nested columns
            }
        )

        with pytest.raises(ValueError, match="Missing nested columns"):
            _extract_dimension_tables(con, df)

    @patch(
        "job_skill_demand.pipeline.transformation._create_dim_table_from_semistructured"
    )
    @patch("job_skill_demand.pipeline.transformation._execute_sql_merge")
    def test_extract_dimension_tables_happy_path(
        self, mock_execute_merge, mock_create_dim
    ):
        con = MagicMock()
        nested_str = '[{"key": "v1"}]'
        df = pd.DataFrame(
            {
                "uuid": ["u1"],
                "sist_endret": pd.to_datetime(["2026-03-01"]),
                "ad_content_work_locations": [nested_str],
                "ad_content_occupation_categories": [nested_str],
                "ad_content_category_list": [nested_str],
            }
        )

        mock_create_dim.return_value = pd.DataFrame({"dummy": [1]})

        _extract_dimension_tables(con, df)

        # Three nested columns -> three dimension tables
        assert mock_create_dim.call_count == 3
        # Three merge operations (one per dimension table)
        assert mock_execute_merge.call_count == 3


class TestBronzeToSilver:
    @patch("job_skill_demand.pipeline.transformation.pd.read_sql_table")
    def test_bronze_to_silver_raises_on_empty_bronze(self, mock_read_sql):
        con = MagicMock()
        mock_read_sql.return_value = pd.DataFrame()

        with pytest.raises(RuntimeError, match="No ingested entries found"):
            bronze_to_silver(con)

    @patch("job_skill_demand.pipeline.transformation._extract_dimension_tables")
    @patch("job_skill_demand.pipeline.transformation._execute_stored_sql")
    @patch("job_skill_demand.pipeline.transformation.pd.read_sql_table")
    def test_bronze_to_silver_happy_path(
        self, mock_read_sql, mock_execute_sql, mock_extract
    ):
        con = MagicMock()
        df = pd.DataFrame(
            {
                "uuid": ["u1"],
                "status": ["ACTIVE"],
                "sist_endret": pd.to_datetime(["2026-03-01"]),
            }
        )
        mock_read_sql.return_value = df

        bronze_to_silver(con)

        assert mock_execute_sql.call_count == 2
        mock_execute_sql.assert_any_call(
            con=con, sql_file_name="populate_feed_entry_inactive_events.sql"
        )
        mock_execute_sql.assert_any_call(con=con, sql_file_name="feed_entries.sql")
        mock_read_sql.assert_called_once()
        mock_extract.assert_called_once()
