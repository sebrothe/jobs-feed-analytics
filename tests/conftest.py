"""Shared test fixtures and configuration."""

import pytest
import pandas as pd
from unittest.mock import MagicMock
import logging

# Configure logging for tests
logging.basicConfig(level=logging.INFO)


@pytest.fixture
def mock_connection():
    """Fixture providing a mock SQLAlchemy connection."""
    return MagicMock()


@pytest.fixture
def sample_dataframe():
    """Fixture providing a sample DataFrame for testing."""
    return pd.DataFrame(
        {
            "id": [1, 2, 3],
            "name": ["Alice", "Bob", "Charlie"],
            "value": [10.5, 20.3, 15.8],
            "created_at": pd.date_range("2026-03-01", periods=3),
        }
    )


@pytest.fixture
def sample_metadata_df():
    """Fixture providing a sample metadata DataFrame."""
    return pd.DataFrame(
        {
            "id": ["meta1", "meta2", "meta3"],
            "date": pd.to_datetime(["2026-03-06", "2026-03-05", "2026-03-04"]),
            "feed_url": ["/api/feed?page=1", "/api/feed?page=2", "/api/feed?page=3"],
            "next_url": ["/api/feed?page=2", "/api/feed?page=3", None],
            "etag": ["etag1", "etag2", "etag3"],
            "last_modified": ["2026-03-06", "2026-03-05", "2026-03-04"],
        }
    )


@pytest.fixture
def sample_entry_df():
    """Fixture providing a sample entry DataFrame."""
    return pd.DataFrame(
        {
            "uuid": ["entry1", "entry2", "entry3"],
            "sist_endret": pd.to_datetime(["2026-03-06", "2026-03-05", "2026-03-04"]),
            "status": ["ACTIVE", "ACTIVE", "INACTIVE"],
            "title": ["Job 1", "Job 2", "Job 3"],
        }
    )
