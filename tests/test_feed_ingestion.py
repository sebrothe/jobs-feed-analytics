"""Tests for feed ingestion pipeline functions."""

import pytest
import pandas as pd
from unittest.mock import patch, MagicMock, call
from job_skill_demand.pipeline.feed_ingestion import (
    latest_metadata_from_db,
    _read_all_metadata,
    list_active_entry_urls,
    filter_entries_to_fetch,
    _get_already_ingested_entries,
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


class TestListActiveEntryUrls:
    """Tests for list_active_entry_urls function."""

    @patch("job_skill_demand.pipeline.feed_ingestion.pd.read_sql_query")
    @patch("job_skill_demand.pipeline.feed_ingestion.text")
    def test_list_active_urls_success(self, mock_text, mock_read):
        """Test successful retrieval of active entry URLs."""
        mock_df = pd.DataFrame(
            {
                "url": ["/entry/1", "/entry/2", "/entry/3"],
                "entry_uuid": ["uuid1", "uuid2", "uuid3"],
                "entry_sist_endret": pd.to_datetime(
                    ["2026-03-06", "2026-03-05", "2026-03-04"]
                ),
            }
        )
        mock_read.return_value = mock_df

        mock_con = MagicMock()
        result = list_active_entry_urls(mock_con)

        assert len(result) == 3
        assert result[0]["url"] == "/entry/1"

    @patch("job_skill_demand.pipeline.feed_ingestion.pd.read_sql_query")
    @patch("job_skill_demand.pipeline.feed_ingestion.text")
    def test_list_active_urls_empty(self, mock_text, mock_read):
        """Test handling of empty active URLs."""
        mock_read.return_value = pd.DataFrame()
        mock_con = MagicMock()

        with pytest.raises(RuntimeError, match="No active entry urls"):
            list_active_entry_urls(mock_con)


class TestGetAlreadyIngestedEntries:
    """Tests for _get_already_ingested_entries function."""

    @patch("job_skill_demand.pipeline.feed_ingestion.pd.read_sql_query")
    def test_get_already_ingested_success(self, mock_read):
        """Test retrieval of already ingested entries."""
        mock_df = pd.DataFrame(
            {
                "uuid": ["uuid1", "uuid2"],
                "sist_endret": pd.to_datetime(["2026-03-06", "2026-03-05"]),
            }
        )
        mock_read.return_value = mock_df

        mock_con = MagicMock()
        result = _get_already_ingested_entries(mock_con)

        assert len(result) == 2
        assert ("uuid1", pd.to_datetime("2026-03-06")) in result

    @patch("job_skill_demand.pipeline.feed_ingestion.pd.read_sql_query")
    def test_get_already_ingested_empty(self, mock_read):
        """Test handling of empty ingested entries."""
        mock_read.return_value = pd.DataFrame()
        mock_con = MagicMock()

        result = _get_already_ingested_entries(mock_con)
        assert len(result) == 0

    @patch("job_skill_demand.pipeline.feed_ingestion.pd.read_sql_query")
    def test_get_already_ingested_error_handling(self, mock_read):
        """Test error handling when query fails."""
        mock_read.side_effect = Exception("Database error")
        mock_con = MagicMock()

        result = _get_already_ingested_entries(mock_con)
        assert result == set()


class TestFilterEntriesToFetch:
    """Tests for filter_entries_to_fetch function."""

    @patch("job_skill_demand.pipeline.feed_ingestion._get_already_ingested_entries")
    def test_filter_entries_all_new(self, mock_get_ingested):
        """Test filtering when all entries are new."""
        mock_get_ingested.return_value = set()

        active_entries = [
            {
                "url": "/entry/1",
                "uuid": "uuid1",
                "sist_endret": pd.to_datetime("2026-03-06"),
            },
            {
                "url": "/entry/2",
                "uuid": "uuid2",
                "sist_endret": pd.to_datetime("2026-03-06"),
            },
        ]

        mock_con = MagicMock()
        result = filter_entries_to_fetch(mock_con, active_entries)

        assert len(result) == 2

    @patch("job_skill_demand.pipeline.feed_ingestion._get_already_ingested_entries")
    def test_filter_entries_skip_duplicates(self, mock_get_ingested):
        """Test filtering skips already ingested entries."""
        mock_get_ingested.return_value = {
            ("uuid1", pd.to_datetime("2026-03-06")),
        }

        active_entries = [
            {
                "url": "/entry/1",
                "uuid": "uuid1",
                "sist_endret": pd.to_datetime("2026-03-06"),
            },
            {
                "url": "/entry/2",
                "uuid": "uuid2",
                "sist_endret": pd.to_datetime("2026-03-06"),
            },
        ]

        mock_con = MagicMock()
        result = filter_entries_to_fetch(mock_con, active_entries)

        assert len(result) == 1
        assert result[0]["url"] == "/entry/2"

    @patch("job_skill_demand.pipeline.feed_ingestion._get_already_ingested_entries")
    def test_filter_entries_updated_entries_included(self, mock_get_ingested):
        """Test that updated entries (same uuid, different sist_endret) are included."""
        mock_get_ingested.return_value = {
            ("uuid1", pd.to_datetime("2026-03-05")),  # Old version
        }

        active_entries = [
            {
                "url": "/entry/1",
                "uuid": "uuid1",
                "sist_endret": pd.to_datetime("2026-03-06"),
            },  # New version
        ]

        mock_con = MagicMock()
        result = filter_entries_to_fetch(mock_con, active_entries)

        assert len(result) == 1  # Should include updated version
