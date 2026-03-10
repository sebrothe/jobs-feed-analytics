"""Utilities for timestamp formatting and conversion."""

import logging
from email.utils import formatdate
import pandas as pd

logger = logging.getLogger(__name__)


def to_rfc1123(value) -> str | None:
    """Convert a timestamp value to RFC 1123 format string for HTTP headers.

    Handles pandas Timestamp, datetime.datetime, and string inputs. Converts
    to UTC and formats as per RFC 1123 specification (e.g., for HTTP
    If-Modified-Since headers).

    Args:
        value: Timestamp to convert. Can be None, pandas.Timestamp,
            datetime.datetime, or string representation of a timestamp.

    Returns:
        str | None: RFC 1123 formatted timestamp string (e.g.,
            'Fri, 06 Mar 2026 10:45:10 GMT'), or None if value is None
            or cannot be parsed.

    Examples:
        to_rfc1123(pd.Timestamp('2026-03-06 10:45:10', tz='UTC'))
        -> 'Fri, 06 Mar 2026 10:45:10 GMT'

        to_rfc1123('2026-03-06T10:45:10Z')
        -> 'Fri, 06 Mar 2026 10:45:10 GMT'
    """
    if value is None:
        return None

    # If it's a pandas Timestamp, convert to Python datetime first
    if isinstance(value, pd.Timestamp):
        dt = value.to_pydatetime()
    elif isinstance(value, str):
        # If it's already a string, parse it
        try:
            dt = pd.to_datetime(value).to_pydatetime()
        except Exception as e:
            logger.warning(f"Could not parse timestamp string '{value}': {e}")
            return None
    else:
        try:
            dt = pd.to_datetime(value).to_pydatetime()
        except Exception as e:
            logger.warning(f"Could not convert value to datetime: {e}")
            return None

    # Convert to RFC 1123 format (use gmtime=True to ensure UTC)
    return formatdate(timeval=dt.timestamp(), localtime=False, usegmt=True)
