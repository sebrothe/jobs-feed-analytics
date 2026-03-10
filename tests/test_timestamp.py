"""Tests for timestamp utility functions."""

import pandas as pd
from datetime import datetime
from job_skill_demand.utils.timestamp import to_rfc1123


class TestToRfc1123:
    """Tests for to_rfc1123 function."""

    def test_none_value_returns_none(self):
        """Test that None input returns None."""
        assert to_rfc1123(None) is None

    def test_pandas_timestamp_conversion(self):
        """Test conversion of pandas Timestamp to RFC 1123."""
        ts = pd.Timestamp("2026-03-06 10:45:10", tz="UTC")
        result = to_rfc1123(ts)
        assert result is not None
        assert "Fri, 06 Mar 2026" in result
        assert "GMT" in result

    def test_string_timestamp_conversion(self):
        """Test conversion of string timestamp to RFC 1123."""
        result = to_rfc1123("2026-03-06 10:45:10")
        assert result is not None
        assert "Fri, 06 Mar 2026" in result

    def test_datetime_conversion(self):
        """Test conversion of datetime object to RFC 1123."""
        dt = datetime(2026, 3, 6, 10, 45, 10)
        result = to_rfc1123(dt)
        assert result is not None
        assert "Fri, 06 Mar 2026" in result

    def test_invalid_string_returns_none(self):
        """Test that invalid string returns None."""
        result = to_rfc1123("not a valid timestamp")
        assert result is None

    def test_rfc1123_format_is_valid(self):
        """Test that output follows RFC 1123 format."""
        result = to_rfc1123("2026-03-06 10:45:10")
        # RFC 1123 format: "Day, DD Mon YYYY HH:MM:SS GMT"
        assert "," in result
        assert "GMT" in result
        assert len(result) > 0

    def test_timezone_aware_timestamp(self):
        """Test timezone-aware timestamp conversion."""
        ts = pd.Timestamp("2026-03-06 10:45:10+02:00")
        result = to_rfc1123(ts)
        assert result is not None
        assert "Fri, 06 Mar 2026" in result
