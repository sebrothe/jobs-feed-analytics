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
# ## 5. Keyword Trends in Job Descriptions (latest month)
#
# Active job positions (vacancies) that mention keywords in description. Stock metrics: positions *live* on last day of month. Bar charts by category group.

# %%
KEYWORD_GROUPS = {
    "Cloud Providers": ["AWS", "GCP", "Azure"],
    "Storage & Compute": [
        "Snowflake", "BigQuery", "Redshift", "Fabric", "Delta Lake",
        "Apache Iceberg", "Apache Hudi", "Spark", "Hadoop", "Databricks", "Trino / Presto",
    ],
    "Databases": ["Postgres", "Microsoft SQL Server", "MySQL", "ClickHouse", "DuckDB"],
    "Ingestion": ["Fivetran", "dlt", "Airbyte", "Stitch", "Kafka", "Debezium"],
    "Orchestration": ["dbt", "Airflow", "Dagster", "Prefect"],
    "Analytics & BI": [
        "Power BI", "Tableau", "Metabase", "Qlik", "Looker",
        "Apache Superset", "Grafana",
    ],
    "Product Analytics": ["Mixpanel", "Growthbook", "Amplitude", "PostHog", "Optimizely"],
    "Data Governance": [
        "Great Expectations", "Monte Carlo", "Datafold", "Alation", "Collibra",
    ],
    "ML/AI": ["MLflow", "SageMaker", "Vertex AI", "Azure ML", "PyTorch"],
    "Infrastructure": ["Docker", "Kubernetes", "Terraform", "Git / GitHub"],
    "Languages": ["Python", "SQL", "Scala"],
}

# %%
with engine.connect() as con:
    df_keywords = pd.read_sql_query(
        text("""
            SELECT month, keyword, active_job_postings, active_vacant_positions
            FROM gold.keyword_occurrences_by_month
            WHERE month >= date_trunc('month', CURRENT_DATE - INTERVAL '12 months')::date
            ORDER BY month, keyword
        """),
        con,
    )

df_keywords["month"] = pd.to_datetime(df_keywords["month"])
latest_month = df_keywords["month"].max()
df_latest = df_keywords[df_keywords["month"] == latest_month]
df_latest.head(20)

# %%
# Matrix view: job positions (vacancies) per category
# Twoday design system: https://design.twoday.com/design-system-for-products
from IPython.display import HTML

HTML(
    '<link href="https://fonts.googleapis.com/css2?family=Libre+Franklin:wght@400;700&display=swap" rel="stylesheet">'
)

n_groups = len(KEYWORD_GROUPS)
n_rows = 4
n_cols = 3

# Twoday colors: gray-900 bg, blue-400 bars, white text (WCAG AA)
TWODAY_BG = "#2B2B2B"
TWODAY_BAR = "#009CE9"
TWODAY_TEXT = "#FFFFFF"
TWODAY_TEXT_SECONDARY = "#E0E0E0"
TWODAY_GRID = "rgba(255, 255, 255, 0.08)"

fig = make_subplots(
    rows=n_rows,
    cols=n_cols,
    subplot_titles=list(KEYWORD_GROUPS.keys()),
    vertical_spacing=0.08,
    horizontal_spacing=0.06,
)

for i, (group_name, keywords) in enumerate(KEYWORD_GROUPS.items()):
    row = i // n_cols + 1
    col = i % n_cols + 1

    df_group = df_latest[df_latest["keyword"].isin(keywords)].copy()
    df_group = df_group[df_group["active_vacant_positions"] > 0]
    df_group = df_group.sort_values("active_vacant_positions", ascending=False)
    if df_group.empty:
        continue

    fig.add_trace(
        go.Bar(
            x=df_group["keyword"],
            y=df_group["active_vacant_positions"],
            name="Job positions",
            marker_color=TWODAY_BAR,
            showlegend=(i == 0),
        ),
        row=row,
        col=col,
    )

# PDF export: A4-ish at 96dpi (794×1123), use 1200×1400 for clarity
CHART_WIDTH = 1200
CHART_HEIGHT = 1400
title_month = latest_month.strftime("%B %Y")

fig.update_layout(
    width=CHART_WIDTH,
    height=CHART_HEIGHT,
    title_text=f"Data engineer tool experience announced by the Norwegian job market in {title_month}",
    title_font=dict(size=18, family="Libre Franklin, sans-serif", color=TWODAY_TEXT),
    legend=dict(
        orientation="h",
        yanchor="bottom",
        y=1.02,
        xanchor="right",
        x=1,
        font=dict(color=TWODAY_TEXT),
    ),
    font=dict(size=12, family="Libre Franklin, sans-serif", color=TWODAY_TEXT_SECONDARY),
    paper_bgcolor=TWODAY_BG,
    plot_bgcolor=TWODAY_BG,
)
fig.update_xaxes(
    tickfont=dict(size=11, color=TWODAY_TEXT),
    tickangle=0,
    showgrid=False,
)
fig.update_yaxes(
    tickfont=dict(size=11, color=TWODAY_TEXT_SECONDARY),
    gridcolor=TWODAY_GRID,
    tickformat="d",
)
fig.update_annotations(font=dict(size=13, family="Libre Franklin, sans-serif", color=TWODAY_TEXT))
fig.show()

# %%
