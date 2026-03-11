"""Tests for timestamp utility functions."""

import pandas as pd
from datetime import datetime, timezone
from job_skill_demand.utils.timestamp import _to_rfc1123


class TestToRfc1123:
    """Tests for _to_rfc1123 function."""

    def test_none_value_returns_none(self):
        """None should return None."""
        assert _to_rfc1123(None) is None

    def test_nat_returns_none(self):
        """NaT should return None."""
        assert _to_rfc1123(pd.NaT) is None

    def test_pandas_timestamp_conversion_utc(self):
        """UTC pandas Timestamp should be formatted as RFC 1123."""
        ts = pd.Timestamp("2026-03-06 10:45:10", tz="UTC")
        result = _to_rfc1123(ts)
        assert result == "Fri, 06 Mar 2026 10:45:10 GMT"

    def test_string_timestamp_conversion_naive_assumed_utc(self):
        """Naive string timestamp should be parsed and formatted consistently."""
        result = _to_rfc1123("2026-03-06 10:45:10")
        assert result == "Fri, 06 Mar 2026 10:45:10 GMT"

    def test_datetime_conversion_naive_assumed_utc(self):
        """Naive datetime should be formatted consistently."""
        dt = datetime(2026, 3, 6, 10, 45, 10)
        result = _to_rfc1123(dt)
        assert result == "Fri, 06 Mar 2026 10:45:10 GMT"

    def test_datetime_conversion_timezone_aware(self):
        """Timezone-aware datetime should be converted to UTC before formatting."""
        dt = datetime(2026, 3, 6, 11, 45, 10, tzinfo=timezone.utc)
        result = _to_rfc1123(dt)
        assert result == "Fri, 06 Mar 2026 11:45:10 GMT"

    def test_invalid_string_returns_none(self):
        """Invalid timestamp string should return None."""
        result = _to_rfc1123("not a valid timestamp")
        assert result is None

    def test_rfc1123_format_is_valid(self):
        """Output should follow RFC 1123 HTTP-date format."""
        result = _to_rfc1123("2026-03-06 10:45:10")
        assert result == "Fri, 06 Mar 2026 10:45:10 GMT"

    def test_timezone_aware_timestamp_is_converted_to_utc(self):
        """Offset-aware timestamp should be normalized to UTC."""
        ts = pd.Timestamp("2026-03-06 10:45:10+02:00")
        result = _to_rfc1123(ts)
        assert result == "Fri, 06 Mar 2026 08:45:10 GMT"

    def test_iso8601_string_with_offset_is_converted_to_utc(self):
        """ISO 8601 string with offset should be normalized to UTC."""
        result = _to_rfc1123("2026-02-18T11:22:30.11+01:00")
        assert result == "Wed, 18 Feb 2026 10:22:30 GMT"
