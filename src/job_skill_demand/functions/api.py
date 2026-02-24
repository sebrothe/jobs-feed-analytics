import requests
from dotenv import set_key, load_dotenv
import os
import logging

from job_skill_demand.utils.paths import _find_env_path

logger = logging.getLogger(__name__)


def _fetch_api_token(token_url: str) -> str:
    response = requests.get(token_url, timeout=10)
    response.raise_for_status()
    token = response.text.strip().split("\n")[-1]
    if not token:
        raise ValueError("Empty token received")
    return token


def _update_api_token(token_url: str, env_filename: str = ".env") -> str:
    env_path = _find_env_path(env_filename)
    token = _fetch_api_token(token_url=token_url)

    env_path.parent.mkdir(parents=True, exist_ok=True)
    set_key(env_path, "API_TOKEN", token)
    os.environ["API_TOKEN"] = token

    logger.info(f"API token updated in {env_path}")
    return token


def _load_api_token(
    token_url: str, env_filename: str = ".env", refresh_token: bool = False
) -> str | None:
    env_path = _find_env_path(env_filename)

    load_dotenv(dotenv_path=env_path, override=True)

    token = os.getenv("API_TOKEN")
    if refresh_token or not token:
        return _update_api_token(token_url=token_url, env_filename=env_filename)
    return token


def _construct_auth_headers(
    token_url: str,
    refresh_token: bool = False,
    last_modified: str | None = None,
    etag: str | None = None,
) -> dict:
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {_load_api_token(token_url=token_url, refresh_token=refresh_token)}",
    }

    if last_modified:
        headers["If-Modified-Since"] = last_modified
    if etag:
        headers["If-None-Match"] = etag

    return headers


def _fetch_feed_url(
    url: str,
    token_url: str,
    last_modified: str | None = None,
    etag: str | None = None,
    timeout: int = 15,
) -> requests.Response:
    response = requests.get(
        url,
        headers=_construct_auth_headers(
            token_url=token_url,
            refresh_token=False,
            last_modified=last_modified,
            etag=etag,
        ),
        timeout=timeout,
    )
    if response.status_code == 401:
        response = requests.get(
            url,
            headers=_construct_auth_headers(
                token_url=token_url,
                refresh_token=True,
                last_modified=last_modified,
                etag=etag,
            ),
            timeout=timeout,
        )
    if response.status_code not in [200, 304]:
        response.raise_for_status()

    return response
