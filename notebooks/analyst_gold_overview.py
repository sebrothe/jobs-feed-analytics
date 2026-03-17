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
# # Analyst — Gold Layer Overview
#
# **For:** Analysts. **Use:** High-level visualization of aggregated job market data. Monthly aggregation, last 12 months.

# %%
import io
import json
import logging
import zipfile
from pathlib import Path
import pandas as pd
import requests
from sqlalchemy import create_engine, text
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# %%
engine = create_engine(
    "postgresql+psycopg2://airflow:airflow@localhost:55432/airflow",
    echo=False,
)


# %% [markdown]
# ## 1. Active Job Postings and Vacant Positions (last 12 months)
#
# Stock metrics: postings that were *live/open* on each day (published on or before that day, not yet expired; NULL expires = never). Shown as last-day-of-month snapshot per month.

# %%
with engine.connect() as con:
    df_active = pd.read_sql_query(
        text("""
            SELECT DISTINCT ON (date_trunc('month', day)::date)
                date_trunc('month', day)::date AS month,
                active_job_postings,
                active_vacant_positions
            FROM gold.counts_by_day
            WHERE day >= CURRENT_DATE - INTERVAL '12 months'
            ORDER BY date_trunc('month', day)::date, day DESC
        """),
        con,
    )

df_active["month"] = pd.to_datetime(df_active["month"])
df_active.head(12)

# %%
fig = make_subplots(
    rows=2, cols=1,
    subplot_titles=("Active job postings (last 12 months)", "Active vacant positions (last 12 months)"),
    shared_xaxes=True,
    vertical_spacing=0.12,
)
fig.add_trace(
    go.Scatter(x=df_active["month"], y=df_active["active_job_postings"], name="Active job postings", line=dict(color="#9b59b6")),
    row=1, col=1,
)
fig.add_trace(
    go.Scatter(x=df_active["month"], y=df_active["active_vacant_positions"], name="Active vacant positions", line=dict(color="#e74c3c")),
    row=2, col=1,
)
fig.update_xaxes(title_text="Month", row=2, col=1)
fig.update_layout(height=500)
fig.show()

# %% [markdown]
# ## 2. Monthly Job Market Trends — Published (last 12 months)
#
# Flow metrics: job postings and vacancies *published* during each month.

# %%
with engine.connect() as con:
    df_counts = pd.read_sql_query(
        text("""
            SELECT
                date_trunc('month', day)::date AS month,
                SUM(total_job_postings) AS total_job_postings,
                SUM(total_positions) AS total_positions
            FROM gold.counts_by_day
            WHERE day >= CURRENT_DATE - INTERVAL '12 months'
            GROUP BY date_trunc('month', day)
            ORDER BY month
        """),
        con,
    )

df_counts["month"] = pd.to_datetime(df_counts["month"])
df_counts.head(12)

# %%
fig = make_subplots(
    rows=2, cols=1,
    subplot_titles=("Monthly job postings (last 12 months)", "Monthly total vacancies (last 12 months)"),
    shared_xaxes=True,
    vertical_spacing=0.12,
)
fig.add_trace(
    go.Scatter(x=df_counts["month"], y=df_counts["total_job_postings"], name="Job postings", line=dict(color="#2ecc71")),
    row=1, col=1,
)
fig.add_trace(
    go.Scatter(x=df_counts["month"], y=df_counts["total_positions"], name="Vacancies", line=dict(color="#3498db")),
    row=2, col=1,
)
fig.update_xaxes(title_text="Month", row=2, col=1)
fig.update_yaxes(title_text="Job postings", row=1, col=1)
fig.update_yaxes(title_text="Total vacancies", row=2, col=1)
fig.update_layout(height=500, showlegend=False)
fig.show()

# %%
# Flow vs stock comparison
fig = make_subplots(
    rows=2, cols=1,
    subplot_titles=("Job postings: published vs active", "Positions: published vs active"),
    shared_xaxes=True,
    vertical_spacing=0.12,
)
fig.add_trace(
    go.Scatter(x=df_counts["month"], y=df_counts["total_job_postings"], name="Published", line=dict(color="#2ecc71")),
    row=1, col=1,
)
fig.add_trace(
    go.Scatter(x=df_active["month"], y=df_active["active_job_postings"], name="Active", line=dict(color="#9b59b6")),
    row=1, col=1,
)
fig.add_trace(
    go.Scatter(x=df_counts["month"], y=df_counts["total_positions"], name="Published", line=dict(color="#3498db")),
    row=2, col=1,
)
fig.add_trace(
    go.Scatter(x=df_active["month"], y=df_active["active_vacant_positions"], name="Active", line=dict(color="#e74c3c")),
    row=2, col=1,
)
fig.update_xaxes(title_text="Month", row=2, col=1)
fig.update_layout(height=500)
fig.show()

# %% [markdown]
# ## 2. Regional Distribution (last 12 months)
#
# Job postings and vacancies by county.

# %%
with engine.connect() as con:
    df_region = pd.read_sql_query(
        text("""
            SELECT
                county,
                SUM(total_job_postings) AS total_job_postings,
                SUM(total_vacancies) AS total_vacancies
            FROM gold.counts_by_region_day
            WHERE day >= CURRENT_DATE - INTERVAL '12 months'
            GROUP BY county
            ORDER BY total_job_postings DESC
        """),
        con,
    )

df_region.head(15)

# %%
top_counties = df_region.head(15)
fig = px.bar(
    top_counties,
    x="total_job_postings",
    y="county",
    orientation="h",
    title="Top 15 counties by job postings (last 12 months)",
    labels={"total_job_postings": "Job postings"},
    color_discrete_sequence=["#3498db"],
)
fig.update_layout(height=500, showlegend=False, yaxis=dict(categoryorder="total descending"))
fig.show()

# %% [markdown]
# ### 2a. Regional Active Postings (latest day)
#
# Active job postings by county (stock metric, snapshot at latest day).

# %%
with engine.connect() as con:
    df_active_region = pd.read_sql_query(
        text("""
            SELECT
                county,
                active_job_postings,
                active_vacant_positions
            FROM gold.counts_by_region_day
            WHERE day = (SELECT MAX(day) FROM gold.counts_by_region_day)
            ORDER BY active_job_postings DESC
        """),
        con,
    )

top_active = df_active_region.head(15)
fig = px.bar(
    top_active,
    x="active_job_postings",
    y="county",
    orientation="h",
    title="Top 15 counties by active job postings (latest day)",
    labels={"active_job_postings": "Active job postings"},
    color_discrete_sequence=["#9b59b6"],
)
fig.update_layout(height=500, showlegend=False, yaxis=dict(categoryorder="total descending"))
fig.show()

# %% [markdown]
# ## 3. Norway Map by Fylke (last 12 months)
#
# Job postings by county (fylke) on a map of Norway.

# %%
FYLKE_TO_FYLKESNUMMER = {
    "oslo": "03", "akershus": "32", "østfold": "31", "buskerud": "33",
    "hedmark": "34", "oppland": "34", "innlandet": "34", "vestfold": "39",
    "telemark": "40", "vestfold og telemark": "38", "aust-agder": "42",
    "vest-agder": "42", "agder": "42", "rogaland": "11", "hordaland": "46",
    "sogn og fjordane": "46", "vestland": "46", "møre og romsdal": "15",
    "sør-trøndelag": "50", "nord-trøndelag": "50", "trøndelag": "50",
    "nordland": "18", "troms": "55", "finnmark": "56",
    "troms og finnmark": "54", "viken": "30",
}

with engine.connect() as con:
    df_map = pd.read_sql_query(
        text("""
            SELECT county, SUM(total_job_postings) AS total_job_postings
            FROM gold.counts_by_region_day
            WHERE day >= CURRENT_DATE - INTERVAL '12 months'
            GROUP BY county
        """),
        con,
    )

df_map["fylkesnummer"] = df_map["county"].str.strip().str.lower().map(FYLKE_TO_FYLKESNUMMER)
df_map = df_map.dropna(subset=["fylkesnummer"])
df_map = df_map.groupby("fylkesnummer", as_index=False)["total_job_postings"].sum()

GEOJSON_ZIP_URL = "https://testnedlasting.geonorge.no/geonorge/Basisdata/Fylker/GeoJSON/Basisdata_0000_Norge_4258_Fylker_GeoJSON.zip"
LOCAL_GEOJSON = Path("notebooks/data/norway_fylker.geojson")

geojson = None
try:
    r = requests.get(GEOJSON_ZIP_URL, timeout=30)
    if r.ok:
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            name = next(n for n in z.namelist() if n.endswith(".geojson"))
            geojson = json.loads(z.read(name))["Fylke"]
except requests.RequestException as e:
    logging.getLogger(__name__).debug("Could not fetch GeoJSON from %s: %s", GEOJSON_ZIP_URL, e)
if geojson is None and LOCAL_GEOJSON.exists():
    geojson = json.loads(LOCAL_GEOJSON.read_text())
    if "Fylke" in geojson:
        geojson = geojson["Fylke"]
if geojson is None:
    raise RuntimeError(
        "Could not fetch Norway fylker GeoJSON. Download from "
        "https://data.norge.no/datasets/74a3d37d-5902-30df-b5f2-17f4a646660d "
        f"and save as {LOCAL_GEOJSON}, or check network."
    )

all_fylker = pd.DataFrame({"fylkesnummer": [f["properties"]["fylkesnummer"] for f in geojson["features"]]})
df_map = all_fylker.merge(df_map, on="fylkesnummer", how="left").fillna(0)
df_map["total_job_postings"] = df_map["total_job_postings"].astype(int)

fig = px.choropleth_mapbox(
    df_map,
    geojson=geojson,
    locations="fylkesnummer",
    color="total_job_postings",
    featureidkey="properties.fylkesnummer",
    mapbox_style="carto-positron",
    center={"lat": 64.0, "lon": 12.0},
    zoom=3.5,
    title="Job postings by fylke (Norway, last 12 months)",
    color_continuous_scale="YlOrRd",
)
fig.update_layout(height=600, margin={"r": 0, "t": 40, "l": 0, "b": 0})
fig.show()

# %% [markdown]
# ## 4. Summary Statistics (last 12 months)
#
# Key metrics from the gold layer.

# %%
with engine.connect() as con:
    summary_flow = pd.read_sql_query(
        text("""
            SELECT
                COUNT(DISTINCT date_trunc('month', day)) AS months_with_data,
                MIN(day) AS first_date,
                MAX(day) AS last_date,
                SUM(total_job_postings) AS total_postings_published,
                SUM(total_positions) AS total_vacancies_published
            FROM gold.counts_by_day
            WHERE day >= CURRENT_DATE - INTERVAL '12 months'
        """),
        con,
    )
    summary_active = pd.read_sql_query(
        text("""
            SELECT
                day AS latest_day,
                active_job_postings,
                active_vacant_positions
            FROM gold.counts_by_day
            WHERE day = (SELECT MAX(day) FROM gold.counts_by_day)
        """),
        con,
    )

display(summary_flow.T)
display(summary_active.T)

# %% [markdown]
# ## 5. Keyword Trends in Job Descriptions (last 12 months)
#
# Active job postings that mention keywords in title or description. Stock metrics: postings *live* on each day. Shown as last-day-of-month snapshot per month.

# %%
with engine.connect() as con:
    df_keywords = pd.read_sql_query(
        text("""
            SELECT month, keyword, active_job_postings, active_vacant_positions
            FROM (
                SELECT
                    date_trunc('month', day)::date AS month,
                    keyword,
                    active_job_postings,
                    active_vacant_positions,
                    ROW_NUMBER() OVER (PARTITION BY date_trunc('month', day), keyword ORDER BY day DESC) AS rn
                FROM gold.keyword_occurrences_by_day
                WHERE day >= CURRENT_DATE - INTERVAL '12 months'
            ) sub
            WHERE rn = 1
            ORDER BY month, keyword
        """),
        con,
    )

df_keywords["month"] = pd.to_datetime(df_keywords["month"])
df_keywords.head(20)

# %%
# Latest month: keyword counts comparison
latest_month = df_keywords["month"].max()
df_keywords[df_keywords["month"] == latest_month].sort_values(
    "active_job_postings", ascending=False
)

# %%
# Cloud platforms time series
cloud_keywords = ["Databricks", "Azure", "AWS", "GCP", "Snowflake"]
df_cloud = df_keywords[df_keywords["keyword"].isin(cloud_keywords)]

fig_cloud = go.Figure()
for kw in df_cloud["keyword"].unique():
    sub = df_cloud[df_cloud["keyword"] == kw]
    fig_cloud.add_trace(
        go.Scatter(
            x=sub["month"],
            y=sub["active_job_postings"],
            name=kw,
            mode="lines+markers",
        )
    )
fig_cloud.update_layout(
    title="Cloud platforms in job descriptions (last 12 months)",
    xaxis_title="Month",
    yaxis_title="Active job postings",
    height=400,
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
)
fig_cloud.show()

# %%
# Skills (including AI) time series
skill_keywords = ["AI", "dbt", "SQL", "Python", "ETL/ELT", "Spark", "BigQuery", "Kafka"]
df_skills = df_keywords[df_keywords["keyword"].isin(skill_keywords)]

fig_skills = go.Figure()
for kw in df_skills["keyword"].unique():
    sub = df_skills[df_skills["keyword"] == kw]
    fig_skills.add_trace(
        go.Scatter(
            x=sub["month"],
            y=sub["active_job_postings"],
            name=kw,
            mode="lines+markers",
        )
    )
fig_skills.update_layout(
    title="Skills in job descriptions (last 12 months)",
    xaxis_title="Month",
    yaxis_title="Active job postings",
    height=400,
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
)
fig_skills.show()

# %%
