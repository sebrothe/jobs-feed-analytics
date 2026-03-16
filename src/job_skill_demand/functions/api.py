import os
import re
import logging
from datetime import datetime

import requests

from job_skill_demand.utils.timestamp import _to_rfc1123

logger = logging.getLogger(__name__)

TOKEN_URL = os.getenv(
    key="TOKEN_URL", default="https://pam-stilling-feed.nav.no/api/publicToken"
)

DEFAULT_TIMEOUT: tuple[int, int] = (5, 60)


def _normalize_timeout(timeout: int | tuple[int, int]) -> tuple[int, int]:
    """Convert int to (int, int) for backward compatibility."""
    return (timeout, timeout) if isinstance(timeout, int) else timeout


def _fetch_api_token(timeout: int | tuple[int, int] = DEFAULT_TIMEOUT) -> str:
    """Fetch a new API token from the token endpoint.

    Makes a request to the token URL and extracts the token from the last line
    of the response.

    Args:
        timeout: Request timeout in seconds, or (connect, read) tuple.
            Defaults to (5, 60).

    Returns:
        str: The API authentication token.

    Raises:
        ValueError: If the response is empty or the token line is blank.
        requests.exceptions.RequestException: If the HTTP request fails.
    """
    token_url = TOKEN_URL
    response = requests.get(url=token_url, timeout=_normalize_timeout(timeout))
    response.raise_for_status()
    lines = response.text.strip().splitlines()
    if not lines:
        raise ValueError("Empty token response")

    token = lines[-1].strip()
    if not re.fullmatch(r"[A-Za-z0-9._\-]+", token):
        raise ValueError("Invalid token format")
    return token


def _load_api_token(
    refresh_token: bool = False,
) -> str:
    """Load or refresh the API token.

    Retrieves the API token from environment variable, or fetches a new one
    if refresh_token is True or the environment variable is not set.

    Args:
        refresh_token: If True, fetch a new token and update the environment.
            Defaults to False.

    Returns:
        str: The API authentication token.
    """
    token = os.getenv(key="API_TOKEN", default=None)

    if refresh_token or not token:
        token = _fetch_api_token()
        os.environ["API_TOKEN"] = token
        logger.info("Token updated")
    return token


def _construct_auth_headers(
    refresh_token: bool = False,
    last_modified: datetime | None = None,
    etag: str | None = None,
) -> dict:
    """Construct HTTP headers for API requests.

    Builds authorization headers with optional conditional request headers
    for caching support (If-Modified-Since, If-None-Match).

    Args:
        refresh_token: If True, fetch a new token for the Bearer auth.
            Defaults to False.
        last_modified: RFC 1123 formatted timestamp for If-Modified-Since
            header. Will be converted to RFC 1123 format if needed.
            Defaults to None.
        etag: Entity tag value for If-None-Match header. Defaults to None.

    Returns:
        dict: Headers dictionary with Authorization, Accept, and optional
            conditional request headers.
    """
    token = _load_api_token(refresh_token=refresh_token)
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
    }

    # Convert last_modified to RFC 1123 format if provided
    if last_modified:
        rfc1123_last_modified = _to_rfc1123(last_modified)
        if rfc1123_last_modified:
            headers["If-Modified-Since"] = rfc1123_last_modified
            logger.debug(f"Set If-Modified-Since: {rfc1123_last_modified}")

    # etag should already be a string from the API response, but keep as-is
    if etag:
        headers["If-None-Match"] = etag

    return headers


def _fetch_feed_url(
    url: str,
    last_modified: datetime | None = None,
    etag: str | None = None,
    timeout: int | tuple[int, int] = DEFAULT_TIMEOUT,
) -> requests.Response:
    """Fetch content from a feed URL with conditional request support.

    Makes HTTP GET requests with authentication headers and conditional caching
    headers. Automatically retries with token refresh on 401 Unauthorized.

    Args:
        url: The URL to fetch from.
        last_modified: Optional last-modified timestamp for conditional
            requests. Defaults to None.
        etag: Optional entity tag for conditional requests. Defaults to None.
        timeout: Request timeout in seconds, or (connect, read) tuple.
            Defaults to (5, 60).

    Returns:
        requests.Response: The HTTP response object (status codes 200 or 304).

    Raises:
        requests.exceptions.HTTPError: If status code is not 200 or 304 after
        retries.
    """
    normalized_timeout = _normalize_timeout(timeout)
    response = requests.get(
        url=url,
        headers=_construct_auth_headers(
            refresh_token=False,
            last_modified=last_modified,
            etag=etag,
        ),
        timeout=normalized_timeout,
    )
    if response.status_code == 401:
        response = requests.get(
            url=url,
            headers=_construct_auth_headers(
                refresh_token=True,
                last_modified=last_modified,
                etag=etag,
            ),
            timeout=normalized_timeout,
        )
    if response.status_code not in [200, 304]:
        response.raise_for_status()

    return response
