# ---
# jupyter:
#   jupytext:
#     formats: ipynb,py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.1
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Dev — API & Feed Debugging
#
# **For:** Developers. **Use:** Conditional request headers, API comparison, and diagnostic queries.

# %%
import requests
import pandas as pd
from sqlalchemy import create_engine, text

from job_skill_demand.functions.api import _construct_auth_headers
from job_skill_demand.utils.sql_resources import _read_sql

# %%
engine = create_engine(
    "postgresql+psycopg2://airflow:airflow@localhost:55432/airflow",
    echo=True,
)

# %% [markdown]
# ## Debug: Conditional request headers (If-Modified-Since, If-None-Match)
#
# Compare response from request *with* conditional headers vs *without*. If both return 200 with identical body when content is unchanged, the server may be ignoring our headers (e.g. wrong format).

# %%
last_modified = pd.to_datetime("2026-03-11 07:00:18.125000+00:00")
etag = None  # optional: add etag string if you have one

headers_with = _construct_auth_headers(last_modified=last_modified, etag=etag)
headers_without = _construct_auth_headers(last_modified=None, etag=None)

print("Headers WITH conditional (If-Modified-Since, If-None-Match):")
for k, v in headers_with.items():
    print(f"  {k}: {v!r}")
print("\nHeaders WITHOUT conditional:")
for k, v in headers_without.items():
    print(f"  {k}: {v!r}")

# %%
API_BASE_URL = "https://pam-stilling-feed.nav.no"
FEED_PAGE_URL = "/api/v1/feed"
url = API_BASE_URL + FEED_PAGE_URL

resp_with = requests.get(url, headers=headers_with, timeout=60)
resp_without = requests.get(url, headers=headers_without, timeout=60)

print(f"With conditional headers:    status={resp_with.status_code}")
print(f"Without conditional headers: status={resp_without.status_code}")

if resp_with.status_code == 200 and resp_without.status_code == 200:
    same_body = resp_with.json() == resp_without.json()
    print(f"Same body: {same_body}")
    if same_body:
        raise RuntimeError(
            "Conditional headers appear to have no effect: both requests returned "
            "identical 200 responses. Check header format (RFC 1123 for "
            "If-Modified-Since, quoted string for If-None-Match)."
        )
elif resp_with.status_code == 304:
    print("With headers returned 304 Not Modified — conditional request is working.")

# %% [markdown]
# ## Time discrepancies: sist_endret between feed pages and entries
#
# Diagnostic query to compare sist_endret between bronze.feed_pages_and_items and bronze.feed_entries_and_ad_content.

# %%
with engine.connect() as con:
    diagnostic_df = pd.read_sql_query(
        sql=text(_read_sql("diagnostic_compare_sist_endret.sql")),
        con=con,
    )

diagnostic_df.head(10)

# %%
diagnostic_df["diff_seconds"].describe()

# %%
diagnostic_df["diff_seconds"].abs().describe()
