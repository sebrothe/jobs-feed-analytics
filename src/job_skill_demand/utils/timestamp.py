"""Utilities for timestamp formatting and conversion."""

import logging
from email.utils import formatdate
import pandas as pd
from datetime import datetime

logger = logging.getLogger(__name__)


def _to_rfc1123(value: datetime) -> str | None:
    """Convert a timestamp to an RFC 1123 / HTTP-date formatted string.

    Normalizes various timestamp representations to UTC and formats them as
    RFC 1123 strings suitable for HTTP headers such as `If-Modified-Since`
    and `Last-Modified`.

    Accepts pandas, Python datetime, and string timestamp inputs. String
    values (e.g., ISO 8601 from the feed API) are parsed using pandas,
    converted to UTC, and formatted as an HTTP-date.

    Args:
        value: Timestamp to convert. May be None, pandas.Timestamp,
            datetime.datetime, or a string representation of a timestamp
            (e.g., ISO 8601).

    Returns:
        str | None: Timestamp formatted as an RFC 1123 HTTP-date
            (e.g., 'Fri, 06 Mar 2026 10:45:10 GMT'), or None if the input
            is None, NaT, or cannot be parsed.

    Examples:
        _to_rfc1123(pd.to_datetime("2026-03-06 10:45:10", utc=True))
        -> 'Fri, 06 Mar 2026 10:45:10 GMT'

        _to_rfc1123("2026-03-06T11:45:10+01:00")
        -> 'Fri, 06 Mar 2026 10:45:10 GMT'
    """
    if value is None or pd.isna(value):
        return None

    ts = pd.to_datetime(value, utc=True, errors="coerce")
    if pd.isna(ts):
        return None

    return formatdate(timeval=ts.timestamp(), localtime=False, usegmt=True)
