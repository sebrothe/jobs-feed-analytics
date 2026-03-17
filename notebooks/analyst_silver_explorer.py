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
# # Analyst — Silver Layer Explorer
#
# **For:** Analysts. **Use:** Exploratory analysis of the silver layer — quick data discovery, shape, and basic patterns.
#
# **Tables:**
# - `silver.feed_entries` — Job postings (title, employer, positioncount, sector, etc.)
# - `silver.work_locations` — Geographic locations (county, city, municipal)
# - `silver.occupations` — Occupation categories (level1, level2)
# - `silver.categories` — ESCO/JANZZ/STYRK skill categories

# %%
import pandas as pd
from sqlalchemy import create_engine, text

engine = create_engine(
    "postgresql+psycopg2://airflow:airflow@localhost:55432/airflow",
    echo=False,
)

# %% [markdown]
# ## 1. Data Shape and Coverage
#
# Row counts and date ranges across silver tables.

# %%
with engine.connect() as con:
    shape = pd.read_sql_query(
        text("""
            SELECT 'feed_entries' AS table_name, COUNT(*) AS n_rows,
                   MIN(published)::text AS min_published, MAX(published)::text AS max_published
            FROM silver.feed_entries
            UNION ALL
            SELECT 'work_locations', COUNT(*), NULL, NULL FROM silver.work_locations
            UNION ALL
            SELECT 'occupations', COUNT(*), NULL, NULL FROM silver.occupations
            UNION ALL
            SELECT 'categories', COUNT(*), NULL, NULL FROM silver.categories
        """),
        con,
    )

shape

# %%
with engine.connect() as con:
    df_sample = pd.read_sql_query(
        text("SELECT * FROM silver.feed_entries LIMIT 5"),
        con,
    )

df_sample

# %% [markdown]
# ## 2. Join Coverage
#
# How many feed entries have work locations, occupations, or categories?

# %%
with engine.connect() as con:
    coverage = pd.read_sql_query(
        text("""
            SELECT
                (SELECT COUNT(*) FROM silver.feed_entries) AS total_entries,
                (SELECT COUNT(DISTINCT f.uuid) FROM silver.feed_entries f
                 INNER JOIN silver.work_locations w ON f.uuid = w.uuid AND f.sist_endret = w.sist_endret) AS with_location,
                (SELECT COUNT(DISTINCT f.uuid) FROM silver.feed_entries f
                 INNER JOIN silver.occupations o ON f.uuid = o.uuid AND f.sist_endret = o.sist_endret) AS with_occupation,
                (SELECT COUNT(DISTINCT f.uuid) FROM silver.feed_entries f
                 INNER JOIN silver.categories c ON f.uuid = c.uuid AND f.sist_endret = c.sist_endret) AS with_category
        """),
        con,
    )

coverage

# %% [markdown]
# ## 3. Sector and Engagement Type
#
# Distribution of job postings by sector and engagement type.

# %%
with engine.connect() as con:
    sector = pd.read_sql_query(
        text("""
            SELECT sector, COUNT(*) AS n
            FROM silver.feed_entries
            WHERE sector IS NOT NULL
            GROUP BY sector
            ORDER BY n DESC
            LIMIT 15
        """),
        con,
    )

sector

# %%
with engine.connect() as con:
    extent = pd.read_sql_query(
        text("""
            SELECT extent, COUNT(*) AS n
            FROM silver.feed_entries
            WHERE extent IS NOT NULL
            GROUP BY extent
            ORDER BY n DESC
        """),
        con,
    )

extent

# %% [markdown]
# ## 4. County Distribution
#
# Counties with the most job postings.

# %%
with engine.connect() as con:
    county = pd.read_sql_query(
        text("""
            SELECT w.county, COUNT(DISTINCT f.uuid) AS job_postings
            FROM silver.feed_entries f
            INNER JOIN silver.work_locations w ON f.uuid = w.uuid AND f.sist_endret = w.sist_endret
            WHERE w.county IS NOT NULL
            GROUP BY w.county
            ORDER BY job_postings DESC
            LIMIT 20
        """),
        con,
    )

county

# %% [markdown]
# ## 5. Occupation Hierarchy
#
# Top occupation level1 and level2 categories.

# %%
with engine.connect() as con:
    occ_level1 = pd.read_sql_query(
        text("""
            SELECT level1, COUNT(*) AS n
            FROM silver.occupations
            WHERE level1 IS NOT NULL
            GROUP BY level1
            ORDER BY n DESC
            LIMIT 15
        """),
        con,
    )

occ_level1

# %%
with engine.connect() as con:
    occ_level2 = pd.read_sql_query(
        text("""
            SELECT level1, level2, COUNT(*) AS n
            FROM silver.occupations
            WHERE level1 IS NOT NULL AND level2 IS NOT NULL
            GROUP BY level1, level2
            ORDER BY n DESC
            LIMIT 20
        """),
        con,
    )

occ_level2

# %% [markdown]
# ## 6. Category Types (ESCO, JANZZ, STYRK)
#
# Distribution of skill categories by type.

# %%
with engine.connect() as con:
    cat_type = pd.read_sql_query(
        text("""
            SELECT category_type, COUNT(*) AS n
            FROM silver.categories
            GROUP BY category_type
            ORDER BY n DESC
        """),
        con,
    )

cat_type

# %%
