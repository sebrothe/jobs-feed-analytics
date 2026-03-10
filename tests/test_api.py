"""Tests for API functions."""

import pytest
from unittest.mock import patch, MagicMock
import os
from job_skill_demand.functions.api import (
    _fetch_api_token,
    _load_api_token,
    _construct_auth_headers,
    _fetch_feed_url,
)


class TestFetchApiToken:
    """Tests for _fetch_api_token function."""

    @patch("job_skill_demand.functions.api.requests.get")
    def test_fetch_api_token_success(self, mock_get):
        """Test successful token fetch from API."""
        mock_response = MagicMock()
        mock_response.text = "Current public token for Nav Job Vacancy Feed:\ntoken123"
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = _fetch_api_token()
        assert result == "token123"
        mock_get.assert_called_once()

    @patch("job_skill_demand.functions.api.requests.get")
    def test_fetch_api_token_empty_response(self, mock_get):
        """Test handling of empty token response."""
        mock_response = MagicMock()
        mock_response.text = ""
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        with pytest.raises(ValueError, match="Empty token response"):
            _fetch_api_token()

    @patch("job_skill_demand.functions.api.requests.get")
    def test_fetch_api_token_whitespace_only(self, mock_get):
        """Test handling of whitespace-only token response."""
        mock_response = MagicMock()
        mock_response.text = "Current public token for Nav Job Vacancy Feed:\n  "
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        with pytest.raises(ValueError, match="Invalid token format"):
            _fetch_api_token()


class TestLoadApiToken:
    """Tests for _load_api_token function."""

    def test_load_api_token_from_env(self):
        """Test loading token from environment variable."""
        with patch.dict(os.environ, {"API_TOKEN": "existing_token"}):
            result = _load_api_token(refresh_token=False)
            assert result == "existing_token"

    @patch("job_skill_demand.functions.api._fetch_api_token")
    def test_load_api_token_refresh(self, mock_fetch):
        """Test token refresh."""
        mock_fetch.return_value = "new_token"
        with patch.dict(os.environ, {}, clear=True):
            result = _load_api_token(refresh_token=True)
            assert result == "new_token"
            mock_fetch.assert_called_once()

    @patch("job_skill_demand.functions.api._fetch_api_token")
    def test_load_api_token_no_env_no_refresh(self, mock_fetch):
        """Test loading token when not in env and refresh=False."""
        mock_fetch.return_value = "fetched_token"
        with patch.dict(os.environ, {}, clear=True):
            result = _load_api_token(refresh_token=False)
            assert result == "fetched_token"


class TestConstructAuthHeaders:
    """Tests for _construct_auth_headers function."""

    @patch("job_skill_demand.functions.api._load_api_token")
    def test_construct_basic_headers(self, mock_token):
        """Test construction of basic auth headers."""
        mock_token.return_value = "test_token"
        headers = _construct_auth_headers()
        assert headers["Authorization"] == "Bearer test_token"
        assert headers["Accept"] == "application/json"

    @patch("job_skill_demand.functions.api._load_api_token")
    def test_construct_headers_with_last_modified(self, mock_token):
        """Test construction of headers with If-Modified-Since."""
        mock_token.return_value = "test_token"
        headers = _construct_auth_headers(last_modified="Fri, 06 Mar 2026 10:45:10 GMT")
        assert "If-Modified-Since" in headers
        assert "Fri, 06 Mar 2026" in headers["If-Modified-Since"]

    @patch("job_skill_demand.functions.api._load_api_token")
    def test_construct_headers_with_etag(self, mock_token):
        """Test construction of headers with If-None-Match."""
        mock_token.return_value = "test_token"
        etag_value = '"abc123def456"'
        headers = _construct_auth_headers(etag=etag_value)
        assert headers["If-None-Match"] == etag_value

    @patch("job_skill_demand.functions.api._load_api_token")
    def test_construct_headers_refresh_token(self, mock_token):
        mock_token.return_value = "refreshed_token"

        headers = _construct_auth_headers(refresh_token=True)

        mock_token.assert_called_once_with(refresh_token=True)
        assert headers["Authorization"] == "Bearer refreshed_token"


class TestFetchFeedUrl:
    """Tests for _fetch_feed_url function."""

    @patch("job_skill_demand.functions.api.requests.get")
    @patch("job_skill_demand.functions.api._construct_auth_headers")
    def test_fetch_feed_url_success(self, mock_headers, mock_get):
        """Test successful feed URL fetch."""
        mock_headers.return_value = {"Authorization": "Bearer token"}
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"data": "test"}
        mock_get.return_value = mock_response

        result = _fetch_feed_url("https://example.com/api/feed")
        assert result.status_code == 200
        assert result.json() == {"data": "test"}

    @patch("job_skill_demand.functions.api.requests.get")
    @patch("job_skill_demand.functions.api._construct_auth_headers")
    def test_fetch_feed_url_304_not_modified(self, mock_headers, mock_get):
        """Test handling of 304 Not Modified response."""
        mock_headers.return_value = {"Authorization": "Bearer token"}
        mock_response = MagicMock()
        mock_response.status_code = 304
        mock_get.return_value = mock_response

        result = _fetch_feed_url("https://example.com/api/feed")
        assert result.status_code == 304

    @patch("job_skill_demand.functions.api.requests.get")
    @patch("job_skill_demand.functions.api._construct_auth_headers")
    def test_fetch_feed_url_401_retry(self, mock_headers, mock_get):
        """Test retry on 401 Unauthorized."""
        mock_headers.side_effect = [
            {"Authorization": "Bearer old_token"},
            {"Authorization": "Bearer new_token"},
        ]
        mock_response_401 = MagicMock()
        mock_response_401.status_code = 401
        mock_response_200 = MagicMock()
        mock_response_200.status_code = 200
        mock_get.side_effect = [mock_response_401, mock_response_200]

        result = _fetch_feed_url("https://example.com/api/feed")
        assert result.status_code == 200
        assert mock_get.call_count == 2

    @patch("job_skill_demand.functions.api.requests.get")
    @patch("job_skill_demand.functions.api._construct_auth_headers")
    def test_fetch_feed_url_error_status(self, mock_headers, mock_get):
        """Test error handling for non-200/304 status codes."""
        mock_headers.return_value = {"Authorization": "Bearer token"}
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.raise_for_status.side_effect = Exception("Server error")
        mock_get.return_value = mock_response

        with pytest.raises(Exception):
            _fetch_feed_url("https://example.com/api/feed")
