"""Tests for feed ingestion pipeline functions."""

import pytest
import pandas as pd
from unittest.mock import patch, MagicMock
from job_skill_demand.pipeline.feed_ingestion import (
    latest_metadata_from_db,
    _read_all_metadata,
    list_entries_to_fetch_from_db,
)


class TestReadAllMetadata:
    """Tests for _read_all_metadata function."""

    @patch("job_skill_demand.pipeline.feed_ingestion.pd.read_sql_table")
    def test_read_all_metadata_success(self, mock_read):
        """Test successful metadata read from database."""
        mock_df = pd.DataFrame(
            {
                "id": ["id1", "id2"],
                "date": pd.to_datetime(["2026-03-06", "2026-03-05"]),
                "content": ["data1", "data2"],
            }
        )
        mock_read.return_value = mock_df

        mock_con = MagicMock()
        result = _read_all_metadata(mock_con)

        assert len(result) == 2
        mock_read.assert_called_once()

    @patch("job_skill_demand.pipeline.feed_ingestion.pd.read_sql_table")
    def test_read_all_metadata_empty(self, mock_read):
        """Test handling of empty metadata table."""
        mock_read.return_value = pd.DataFrame()
        mock_con = MagicMock()

        result = _read_all_metadata(mock_con)
        assert len(result) == 0


class TestLatestMetadataFromDb:
    """Tests for latest_metadata_from_db function."""

    @patch("job_skill_demand.pipeline.feed_ingestion._read_all_metadata")
    def test_latest_metadata_success(self, mock_read_all):
        """Test retrieval of latest metadata row."""
        mock_df = pd.DataFrame(
            {
                "id": ["id1", "id2"],
                "date": pd.to_datetime(["2026-03-06", "2026-03-05"]),
                "content": ["latest", "old"],
            }
        )
        mock_read_all.return_value = mock_df

        mock_con = MagicMock()
        result = latest_metadata_from_db(mock_con)

        assert len(result) == 1
        assert result.iloc[0]["content"] == "latest"

    @patch("job_skill_demand.pipeline.feed_ingestion._read_all_metadata")
    def test_latest_metadata_empty(self, mock_read_all):
        """Test handling of empty metadata."""
        mock_read_all.return_value = pd.DataFrame()
        mock_con = MagicMock()

        with pytest.raises(RuntimeError, match="No metadata found"):
            latest_metadata_from_db(mock_con)

    @patch("job_skill_demand.pipeline.feed_ingestion._read_all_metadata")
    def test_latest_metadata_uses_date_and_id(self, mock_read_all):
        """Test that latest metadata is selected by date and id."""
        mock_df = pd.DataFrame(
            {
                "id": ["id1", "id2", "id3"],
                "date": pd.to_datetime(["2026-03-05", "2026-03-06", "2026-03-06"]),
                "value": [1, 2, 3],
            }
        )
        mock_read_all.return_value = mock_df

        mock_con = MagicMock()
        result = latest_metadata_from_db(mock_con)

        # Should get the row with latest date
        assert result.iloc[0]["date"] == pd.to_datetime("2026-03-06")


class TestListEntriesToFetchFromDb:
    """Tests for list_entries_to_fetch_from_db function."""

    @patch("job_skill_demand.pipeline.feed_ingestion.pd.read_sql_query")
    @patch("job_skill_demand.pipeline.feed_ingestion.text")
    def test_list_entries_to_fetch_success(self, mock_text, mock_read):
        """Test successful retrieval of entries to fetch."""
        mock_df = pd.DataFrame(
            {
                "url": ["/entry/1", "/entry/2"],
                "uuid": ["uuid1", "uuid2"],
                "sist_endret": pd.to_datetime(
                    ["2026-03-06T10:00:00Z", "2026-03-06T11:00:00Z"]
                ),
            }
        )
        mock_read.return_value = mock_df

        mock_con = MagicMock()
        result = list_entries_to_fetch_from_db(mock_con)

        assert len(result) == 2
        assert result[0]["url"] == "/entry/1"

    @patch("job_skill_demand.pipeline.feed_ingestion.pd.read_sql_query")
    @patch("job_skill_demand.pipeline.feed_ingestion.text")
    def test_list_entries_to_fetch_empty(self, mock_text, mock_read):
        """Test handling when there are no entries to fetch."""
        mock_read.return_value = pd.DataFrame()
        mock_con = MagicMock()

        result = list_entries_to_fetch_from_db(mock_con)

        assert result == []
