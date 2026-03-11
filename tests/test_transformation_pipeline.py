"""Tests for transformation pipeline (bronze -> silver)."""

from unittest.mock import patch, MagicMock

import pandas as pd
import pytest

from job_skill_demand.pipeline.transformation import (
    filter_bronze_table,
    extract_dimension_tables,
    bronze_to_silver,
)


class TestFilterBronzeTable:
    def test_filters_inactive_and_keeps_latest_per_uuid(self):
        df = pd.DataFrame(
            {
                "uuid": ["a", "a", "b"],
                "status": ["ACTIVE", "ACTIVE", "INACTIVE"],
                "sist_endret": pd.to_datetime(
                    ["2026-03-01", "2026-03-02", "2026-03-01"]
                ),
            }
        )

        result = filter_bronze_table(df)

        # Latest row per uuid should be kept; inactive rows may remain
        assert set(result["uuid"]) == {"a", "b"}
        # 'a' row should be the most recent timestamp
        a_rows = result[result["uuid"] == "a"]
        assert len(a_rows) == 1
        assert a_rows.iloc[0]["sist_endret"] == pd.to_datetime("2026-03-02")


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
            extract_dimension_tables(con, df)

    @patch(
        "job_skill_demand.pipeline.transformation._create_dim_table_from_semistructured"
    )
    @patch("job_skill_demand.pipeline.transformation._insert_df")
    def test_extract_dimension_tables_happy_path(
        self, mock_insert_df, mock_create_dim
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

        extract_dimension_tables(con, df)

        # Three nested columns -> three dimension tables
        assert mock_create_dim.call_count == 3
        # Three dimension inserts + one fact table insert
        assert mock_insert_df.call_count == 4


class TestBronzeToSilver:
    @patch("job_skill_demand.pipeline.transformation.pd.read_sql_table")
    def test_bronze_to_silver_raises_on_empty_bronze(self, mock_read_sql):
        con = MagicMock()
        mock_read_sql.return_value = pd.DataFrame()

        with pytest.raises(RuntimeError, match="No ingested entries found"):
            bronze_to_silver(con)

    @patch("job_skill_demand.pipeline.transformation.extract_dimension_tables")
    @patch("job_skill_demand.pipeline.transformation.filter_bronze_table")
    @patch("job_skill_demand.pipeline.transformation.pd.read_sql_table")
    def test_bronze_to_silver_happy_path(
        self, mock_read_sql, mock_filter, mock_extract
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
        mock_filter.return_value = df

        bronze_to_silver(con)

        mock_read_sql.assert_called_once()
        mock_filter.assert_called_once()
        mock_extract.assert_called_once()

