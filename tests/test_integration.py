"""Integration tests for end-to-end pipeline flows."""

import pytest
from unittest.mock import patch, MagicMock
from job_skill_demand.pipeline.feed_ingestion import (
    ingest_feed_pages,
    ingest_feed_entries,
    _crawl_feed_pages,
)


@pytest.mark.integration
class TestIngestFeedPagesIntegration:
    """Integration tests for feed page ingestion."""

    @patch("job_skill_demand.pipeline.feed_ingestion.latest_metadata_from_db")
    @patch("job_skill_demand.pipeline.feed_ingestion._crawl_feed_pages")
    def test_ingest_feed_pages_basic_flow(self, mock_crawl, mock_latest):
        mock_con = MagicMock()
        mock_latest.side_effect = RuntimeError("No metadata found in database")

        ingest_feed_pages(con=mock_con)

        mock_crawl.assert_called_once()

    @patch("job_skill_demand.pipeline.feed_ingestion.latest_metadata_from_db")
    @patch("job_skill_demand.pipeline.feed_ingestion._crawl_feed_pages")
    def test_ingest_feed_pages_uses_last_fetched_feed_url(
        self, mock_crawl, mock_latest
    ):
        """After first run, start from last fetched page (feed_url) not default."""
        import pandas as pd

        mock_con = MagicMock()
        mock_latest.return_value = pd.DataFrame(
            [
                {
                    "feed_url": "/api/v1/feed?page=5000",
                    "last_modified": pd.Timestamp("2026-03-11 07:00:18", tz="UTC"),
                    "etag": "abc123",
                }
            ]
        )

        ingest_feed_pages(con=mock_con)

        mock_crawl.assert_called_once()
        call_kwargs = mock_crawl.call_args[1]
        assert (
            call_kwargs["start_url"]
            == "https://pam-stilling-feed.nav.no/api/v1/feed?page=5000"
        )
        assert call_kwargs["last_modified"] is not None
        assert call_kwargs["etag"] == "abc123"


@patch("job_skill_demand.pipeline.feed_ingestion._fetch_feed_url")
@patch("job_skill_demand.pipeline.feed_ingestion._execute_sql_merge")
def test_crawl_feed_pages_with_pagination(mock_merge, mock_fetch):
    first_response = MagicMock()
    first_response.status_code = 200
    first_response.json.return_value = {
        "next_url": "/api/feed?page=2",
        "items": [{"item": 1}],
    }
    first_response.headers = {
        "date": "Fri, 06 Mar 2026 10:45:10 GMT",
        "etag": "etag1",
        "last-modified": "Fri, 06 Mar 2026 10:45:10 GMT",
    }

    second_response = MagicMock()
    second_response.status_code = 200
    second_response.json.return_value = {
        "next_url": None,
        "items": [{"item": 2}],
    }
    second_response.headers = {
        "date": "Fri, 06 Mar 2026 10:45:10 GMT",
        "etag": "etag2",
        "last-modified": "Fri, 06 Mar 2026 10:45:10 GMT",
    }

    mock_fetch.side_effect = [first_response, second_response]

    mock_con = MagicMock()
    mock_tx = MagicMock()
    mock_tx.__enter__.return_value = mock_tx
    mock_tx.__exit__.return_value = None
    mock_con.begin_nested.return_value = mock_tx

    _crawl_feed_pages(
        start_url="https://example.com/api/feed",
        con=mock_con,
        last_modified=None,
        etag=None,
        batch_pages=500,
        timeout=60,
    )

    assert mock_fetch.call_count == 2


@pytest.mark.integration
class TestIngestFeedEntriesIntegration:
    """Integration tests for feed entries ingestion."""

    @patch("job_skill_demand.pipeline.feed_ingestion.list_entries_to_fetch_from_db")
    @patch("job_skill_demand.pipeline.feed_ingestion._fetch_feed_url")
    @patch("job_skill_demand.pipeline.feed_ingestion._flush_data")
    def test_ingest_feed_entries_basic_flow(
        self, mock_flush, mock_fetch, mock_list_entries
    ):
        mock_list_entries.return_value = [
            {
                "url": "/api/entry/1",
                "uuid": "uuid1",
                "sist_endret": "2026-03-06",
            }
        ]

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "uuid": "uuid1",
            "status": "ACTIVE",
            "sist_endret": "2026-03-06",
            "ad_content": {
                "title": "Test Job",
                "contactList": {"should": "be_removed"},
            },
        }
        mock_response.headers = {"date": "Fri, 06 Mar 2026 10:45:10 GMT"}
        mock_fetch.return_value = mock_response

        mock_con = MagicMock()
        mock_tx = MagicMock()
        mock_tx.__enter__.return_value = mock_tx
        mock_tx.__exit__.return_value = None
        mock_con.begin_nested.return_value = mock_tx

        ingest_feed_entries(con=mock_con)

        mock_fetch.assert_called_once()
        mock_flush.assert_called_once()

        flushed_data = mock_flush.call_args.kwargs["data"]
        assert flushed_data[0]["date"] == "Fri, 06 Mar 2026 10:45:10 GMT"
        assert "contactList" not in flushed_data[0]["ad_content"]

    @patch("job_skill_demand.pipeline.feed_ingestion.list_entries_to_fetch_from_db")
    @patch("job_skill_demand.pipeline.feed_ingestion._fetch_feed_url")
    @patch("job_skill_demand.pipeline.feed_ingestion._execute_sql_merge")
    @patch("job_skill_demand.pipeline.feed_ingestion._flush_data")
    def test_ingest_feed_entries_skips_non_active(
        self, mock_flush, mock_execute_merge, mock_fetch, mock_list_entries
    ):
        mock_list_entries.return_value = [
            {
                "url": "/api/entry/1",
                "uuid": "uuid1",
                "sist_endret": "2026-03-06",
            }
        ]

        mock_response = MagicMock()
        mock_response.json.return_value = {
            "uuid": "uuid1",
            "status": "INACTIVE",
            "sist_endret": "2026-03-06",
            "ad_content": {"title": "Test Job"},
        }
        mock_response.headers = {"date": "Fri, 06 Mar 2026 10:45:10 GMT"}
        mock_fetch.return_value = mock_response

        mock_con = MagicMock()
        mock_tx = MagicMock()
        mock_tx.__enter__.return_value = mock_tx
        mock_tx.__exit__.return_value = None
        mock_con.begin_nested.return_value = mock_tx

        ingest_feed_entries(con=mock_con)

        mock_fetch.assert_called_once()
        mock_flush.assert_not_called()
        mock_execute_merge.assert_called_once()
        call_kwargs = mock_execute_merge.call_args.kwargs
        assert call_kwargs["sql_file_name"] == "merge_inactive_events_from_temp.sql"
        df = call_kwargs["df"]
        assert len(df) == 1
        assert df.iloc[0]["uuid"] == "uuid1"
        assert df.iloc[0]["sist_endret"] == "2026-03-06"
