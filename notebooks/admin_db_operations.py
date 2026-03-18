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
#     display_name: .venv
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Admin — Database Operations
#
# **For:** Platform admins. **Use:** Schema bootstrap, DDL refresh, and server checks.

# %%
import pandas as pd
from urllib.parse import urljoin
from sqlalchemy import create_engine, text

from job_skill_demand.pipeline.bootstrap_database import bootstrap_database
from job_skill_demand.functions.api import _fetch_feed_url
from job_skill_demand.functions.database import _validate_df
from job_skill_demand.functions.transform import _standard_colnames

# %%
engine = create_engine(
    "postgresql+psycopg2://airflow:airflow@localhost:55432/airflow",
    echo=True,
)

# %% [markdown]
# ## Server version check

# %%
with engine.connect() as con:
    df = pd.read_sql_query(
        text("SELECT version(), current_setting('data_directory') AS data_dir;"),
        con,
    )
pd.set_option('display.max_colwidth', None)
print(df)

# %% [markdown]
# ## DDL refresh / drop tables
#
# Use this section to quickly drop silver and gold tables during development when you change DDLs in `schema/silver` or `schema/gold`. After running the DROP cells below, rerun the bootstrap (next section) and then the bronze→silver→gold pipeline to fully recreate data.

# %%
silver_tables = [
    "silver.feed_entries",
    "silver.work_locations",
    "silver.occupations",
    "silver.categories",
]

with engine.connect() as con:
    for tbl in silver_tables:
        con.execute(text(f"DROP TABLE IF EXISTS {tbl} CASCADE"))
    con.commit()

# %%
gold_tables = [
    "gold.counts_by_region_day",
    "gold.counts_by_day",
    "gold.keyword_occurrences_by_month",
]

with engine.connect() as con:
    for tbl in gold_tables:
        con.execute(text(f"DROP TABLE IF EXISTS {tbl} CASCADE"))
    con.commit()

# %% [markdown]
# ## Bootstrap database
#
# Run once to (re)create schemas bronze/silver/gold and their tables from DDL files.

# %%
with engine.begin() as con:
    bootstrap_database(con)

# %% [markdown]
# ## Schema drift check
#
# Compares NAV API response structure to bronze schema. Fetches sample entries,
# flattens using the same logic as ingestion, and calls `_validate_df`:
# - **Missing columns** (API removed fields): raises `ValueError` — investigate.
# - **Extra columns** (API added fields): logs warning — consider adding to schema.
#
# Requires network access and API auth. Run after bootstrap so the bronze table exists.

# %%
API_BASE_URL = "https://pam-stilling-feed.nav.no"
FEED_PAGE_URL = "/api/v1/feed"
SAMPLE_ENTRIES = 2

# %%
response = _fetch_feed_url(
    url=urljoin(API_BASE_URL, FEED_PAGE_URL),
    timeout=60,
)
payload = response.json()
items = payload.get("items", [])

# %%
entries_sample = []
for item in items[:SAMPLE_ENTRIES]:
    entry_url = urljoin(API_BASE_URL, item.get("url", ""))
    if not entry_url or entry_url == API_BASE_URL:
        continue
    entry_response = _fetch_feed_url(url=entry_url, timeout=60)
    entry_json = entry_response.json()
    entry_json["date"] = entry_response.headers.get("date")
    if "ad_content" in entry_json:
        entry_json["ad_content"].pop("contactList", None)
    if entry_json.get("status") == "ACTIVE":
        entries_sample.append(entry_json)

# %%
if entries_sample:
    df_sample = pd.json_normalize(entries_sample)
    df_sample.columns = _standard_colnames(df_sample.columns)
    with engine.connect() as con:
        table_columns = _validate_df(
            con=con,
            schema_name="bronze",
            table_name="feed_entries_and_ad_content",
            df=df_sample,
        )
    print(f"Schema drift check passed. {len(table_columns)} columns validated.")
else:
    print("No ACTIVE entries in sample; drift check skipped.")

# %%
