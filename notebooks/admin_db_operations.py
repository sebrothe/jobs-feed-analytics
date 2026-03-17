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
# # Admin — Database Operations
#
# **For:** Platform admins. **Use:** Schema bootstrap, DDL refresh, and server checks.

# %%
import pandas as pd
from sqlalchemy import create_engine, text

from job_skill_demand.pipeline.bootstrap_database import bootstrap_database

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
    "gold.counts_by_day",
    "gold.counts_by_region_day",
    "gold.keyword_occurrences_by_day",
    # Legacy
    "gold.aggregated_counts",
    "gold.active_counts_by_day",
    "gold.counts_by_region",
    "gold.active_counts_by_region_day",
    "gold.aggregated_counts_by_region",
    "gold.active_counts_by_month",
    "gold.active_counts_by_region_month",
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

# %%
