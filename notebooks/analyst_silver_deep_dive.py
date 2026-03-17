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
# # Analyst — Silver Layer Deep Dive
#
# **For:** Analysts. **Use:** In-depth analytics on the silver layer — job market dynamics, geographic patterns, occupation demand, and skill taxonomy usage.

# %%
import pandas as pd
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
# ## Exploratory Question 1: How does job posting volume vary by published date?
#
# Time series of job postings and vacancies from silver.feed_entries.

# %%
with engine.connect() as con:
    df_daily = pd.read_sql_query(
        text("""
            SELECT
                CAST(published AS DATE) AS published,
                COUNT(DISTINCT uuid) AS job_postings,
                COALESCE(SUM(positioncount), 0)::BIGINT AS vacancies
            FROM silver.feed_entries
            WHERE published IS NOT NULL
            GROUP BY CAST(published AS DATE)
            ORDER BY published
        """),
        con,
    )

df_daily["published"] = pd.to_datetime(df_daily["published"])
df_daily.head(10)

# %%
fig = go.Figure()
fig.add_trace(
    go.Scatter(x=df_daily["published"], y=df_daily["job_postings"],
    name="Job postings", line=dict(color="#3498db"), yaxis="y")
)
fig.add_trace(
    go.Scatter(x=df_daily["published"], y=df_daily["vacancies"],
    name="Vacancies", line=dict(color="#e74c3c"), yaxis="y2")
)
fig.update_layout(
    title="Job postings vs vacancies over time (silver layer)",
    xaxis=dict(title="Date"),
    yaxis=dict(title="Job postings", side="left"),
    yaxis2=dict(title="Vacancies", side="right", overlaying="y"),
    height=400,
    legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01),
)
fig.show()

# %% [markdown]
# ## Exploratory Question 2: Which counties dominate job postings, and how does this compare to vacancies?
#
# Compare job postings vs total vacancies by county.

# %%
with engine.connect() as con:
    df_county = pd.read_sql_query(
        text("""
            SELECT
                w.county,
                COUNT(DISTINCT f.uuid) AS job_postings,
                COALESCE(SUM(f.positioncount), 0)::BIGINT AS vacancies
            FROM silver.feed_entries f
            INNER JOIN silver.work_locations w ON f.uuid = w.uuid AND f.sist_endret = w.sist_endret
            WHERE w.county IS NOT NULL
            GROUP BY w.county
            ORDER BY job_postings DESC
            LIMIT 20
        """),
        con,
    )

df_county

# %%
top = df_county.head(12)
fig = make_subplots(rows=1, cols=2, subplot_titles=("Top counties by job postings", "Top counties by vacancies"))
fig.add_trace(
    go.Bar(y=top["county"][::-1], x=top["job_postings"][::-1], orientation="h", marker_color="#3498db", name="Job postings"),
    row=1, col=1,
)
fig.add_trace(
    go.Bar(y=top["county"][::-1], x=top["vacancies"][::-1], orientation="h", marker_color="#e74c3c", name="Vacancies"),
    row=1, col=2,
)
fig.update_xaxes(title_text="Job postings", row=1, col=1)
fig.update_xaxes(title_text="Vacancies", row=1, col=2)
fig.update_layout(height=450, showlegend=False)
fig.show()

# %% [markdown]
# ## Exploratory Question 3: What is the average positions per posting by sector?
#
# Sectors with high vacancy-per-posting ratios may indicate bulk hiring.

# %%
with engine.connect() as con:
    df_sector = pd.read_sql_query(
        text("""
            SELECT
                sector,
                COUNT(*) AS postings,
                COALESCE(SUM(positioncount), 0)::BIGINT AS vacancies,
                ROUND(AVG(COALESCE(positioncount, 1))::numeric, 2) AS avg_positions_per_posting
            FROM silver.feed_entries
            WHERE sector IS NOT NULL
            GROUP BY sector
            HAVING COUNT(*) >= 50
            ORDER BY postings DESC
            LIMIT 15
        """),
        con,
    )

df_sector

# %%
fig = px.bar(
    df_sector,
    x="avg_positions_per_posting",
    y="sector",
    orientation="h",
    title="Average vacancies per job posting by sector",
    labels={"avg_positions_per_posting": "Avg positions per posting"},
    color_discrete_sequence=["#3498db"],
)
fig.update_layout(height=500, showlegend=False)
fig.show()

# %% [markdown]
# ## Exploratory Question 4: How are occupations distributed across level1 categories?
#
# Occupation hierarchy analysis.

# %%
with engine.connect() as con:
    df_occ = pd.read_sql_query(
        text("""
            SELECT level1, level2, COUNT(*) AS n
            FROM silver.occupations
            WHERE level1 IS NOT NULL AND level2 IS NOT NULL
            GROUP BY level1, level2
            ORDER BY level1, n DESC
        """),
        con,
    )

df_occ.head(20)

# %%
level1_totals = df_occ.groupby("level1")["n"].sum().sort_values(ascending=False).head(12).reset_index()
fig = px.bar(
    level1_totals,
    x="n",
    y="level1",
    orientation="h",
    title="Occupation demand by level1 category",
    labels={"n": "Job postings"},
    color_discrete_sequence=["#9b59b6"],
)
fig.update_layout(height=500, showlegend=False)
fig.update_yaxes(autorange="reversed")
fig.show()

# %% [markdown]
# ## Exploratory Question 5: Which skill categories (ESCO/JANZZ/STYRK) are most common?
#
# Top skill names by category type.

# %%
with engine.connect() as con:
    df_cat = pd.read_sql_query(
        text("""
            SELECT category_type, name, COUNT(*) AS n
            FROM silver.categories
            WHERE name IS NOT NULL AND name != ''
            GROUP BY category_type, name
            ORDER BY category_type, n DESC
        """),
        con,
    )

df_cat.head(25)

# %%
fig = make_subplots(rows=1, cols=3, subplot_titles=("Top skills (ESCO)", "Top skills (JANZZ)", "Top skills (STYRK08)"))
for idx, cat_type in enumerate(["ESCO", "JANZZ", "STYRK08"]):
    subset = df_cat[df_cat["category_type"] == cat_type].head(10).iloc[::-1]
    if not subset.empty:
        fig.add_trace(
            go.Bar(y=subset["name"], x=subset["n"], orientation="h", marker_color="#3498db"),
            row=1, col=idx + 1,
        )
fig.update_xaxes(title_text="Count", row=1, col=1)
fig.update_xaxes(title_text="Count", row=1, col=2)
fig.update_xaxes(title_text="Count", row=1, col=3)
fig.update_layout(height=450, showlegend=False)
fig.show()

# %% [markdown]
# ## Exploratory Question 6: County × Occupation cross-tabulation
#
# Which regions have the most demand for which occupation types?

# %%
with engine.connect() as con:
    df_cross = pd.read_sql_query(
        text("""
            SELECT
                w.county,
                o.level1 AS occupation,
                COUNT(DISTINCT f.uuid) AS job_postings
            FROM silver.feed_entries f
            INNER JOIN silver.work_locations w ON f.uuid = w.uuid AND f.sist_endret = w.sist_endret
            INNER JOIN silver.occupations o ON f.uuid = o.uuid AND f.sist_endret = o.sist_endret
            WHERE w.county IS NOT NULL AND o.level1 IS NOT NULL
            GROUP BY w.county, o.level1
        """),
        con,
    )

df_cross.head(15)

# %%
top_counties = df_cross.groupby("county")["job_postings"].sum().nlargest(8).index.tolist()
top_occ = df_cross.groupby("occupation")["job_postings"].sum().nlargest(8).index.tolist()

pivot = df_cross[
    df_cross["county"].isin(top_counties) & df_cross["occupation"].isin(top_occ)
].pivot(index="county", columns="occupation", values="job_postings").fillna(0)

fig = px.imshow(
    pivot,
    labels=dict(x="Occupation", y="County", color="Job postings"),
    color_continuous_scale="YlGnBu",
    aspect="auto",
    title="Job postings: County × Occupation (top 8 each)",
    text_auto=".0f",
)
fig.update_layout(height=500)
fig.show()

# %% [markdown]
# ## Exploratory Question 7: Engagement type and extent
#
# Full-time vs part-time and other employment types.

# %%
with engine.connect() as con:
    df_extent = pd.read_sql_query(
        text("""
            SELECT extent, COUNT(*) AS n
            FROM silver.feed_entries
            WHERE extent IS NOT NULL
            GROUP BY extent
            ORDER BY n DESC
        """),
        con,
    )

fig = px.pie(
    df_extent,
    values="n",
    names="extent",
    title="Job postings by extent (full-time, part-time, etc.)",
)
fig.update_traces(textposition="inside", textinfo="percent+label")
fig.update_layout(height=450)
fig.show()

# %%
