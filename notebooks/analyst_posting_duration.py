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
# # Analyst — Job Posting Duration and Expiration
#
# **For:** Analysts. **Use:** Analyze how long job postings are published before expiration,
# identify postings without defined expiration, and flag postings with suspiciously late
# expiration dates (e.g., year 2999 or 9999).
#
# **Note:** When available, `when_inactive` (from `bronze.feed_entry_inactive_events`) records
# when we observed a posting as INACTIVE in the feed; this overrides `expires` for stock logic.
# Postings with `expires IS NULL` or very late expiration are treated as "never expire" unless
# `when_inactive` is set.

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
# ## 1. Expiration Coverage
#
# Count and percentage of postings by expiration type: no expiration (NULL), far-future
# (year >= 2999), or normal.

# %%
with engine.connect() as con:
    df_coverage = pd.read_sql_query(
        text("""
            SELECT
                CASE
                    WHEN expires IS NULL THEN 'no_expiration'
                    WHEN EXTRACT(YEAR FROM expires) >= 2999 THEN 'far_future'
                    ELSE 'normal'
                END AS expiration_type,
                COUNT(*) AS postings,
                COALESCE(SUM(positioncount), 0)::BIGINT AS vacancies
            FROM silver.feed_entries
            WHERE published IS NOT NULL
            GROUP BY 1
        """),
        con,
    )

df_coverage["pct_postings"] = (
    100 * df_coverage["postings"] / df_coverage["postings"].sum()
).round(1)
df_coverage

# %%
fig = make_subplots(
    rows=1,
    cols=2,
    subplot_titles=("Postings by expiration type", "Vacancies by expiration type"),
    specs=[[{"type": "bar"}, {"type": "pie"}]],
)
fig.add_trace(
    go.Bar(
        x=df_coverage["expiration_type"],
        y=df_coverage["postings"],
        marker_color=["#e74c3c", "#f39c12", "#27ae60"],
        text=df_coverage["pct_postings"].astype(str) + "%",
        textposition="outside",
    ),
    row=1,
    col=1,
)
fig.add_trace(
    go.Pie(
        labels=df_coverage["expiration_type"],
        values=df_coverage["postings"],
        hole=0.4,
        marker_colors=["#e74c3c", "#f39c12", "#27ae60"],
    ),
    row=1,
    col=2,
)
fig.update_xaxes(title_text="Expiration type", row=1, col=1)
fig.update_yaxes(title_text="Job postings", row=1, col=1)
fig.update_layout(height=400, showlegend=False)
fig.show()

# %% [markdown]
# ## 2. When-Inactive Coverage
#
# Postings with `when_inactive` set were observed as INACTIVE in the feed; stock logic uses
# this instead of `expires` for the effective end date.

# %%
with engine.connect() as con:
    df_when_inactive = pd.read_sql_query(
        text("""
            SELECT
                CASE WHEN when_inactive IS NOT NULL THEN 'has_when_inactive' ELSE 'expires_only' END AS end_source,
                COUNT(*) AS postings,
                COALESCE(SUM(positioncount), 0)::BIGINT AS vacancies
            FROM silver.feed_entries
            WHERE published IS NOT NULL
            GROUP BY 1
        """),
        con,
    )

df_when_inactive["pct"] = (
    100 * df_when_inactive["postings"] / df_when_inactive["postings"].sum()
).round(1)
df_when_inactive

# %% [markdown]
# ## 3. When-Inactive vs Expires and Duration
#
# For postings with `when_inactive` set: compare when_inactive to expires, and compute
# duration as published → when_inactive (actual time the posting was live).

# %%
with engine.connect() as con:
    df_when_vs_expires = pd.read_sql_query(
        text("""
            SELECT
                CASE
                    WHEN when_inactive > expires THEN 'when_inactive_after_expires'
                    WHEN when_inactive < expires THEN 'when_inactive_before_expires'
                    WHEN when_inactive = expires THEN 'when_inactive_at_expires'
                END AS comparison,
                COUNT(DISTINCT uuid) AS postings
            FROM silver.feed_entries
            WHERE when_inactive IS NOT NULL AND expires IS NOT NULL
            GROUP BY 1
        """),
        con,
    )

df_when_vs_expires

# %%
with engine.connect() as con:
    df_duration_when_inactive = pd.read_sql_query(
        text("""
            SELECT
                MIN(when_inactive::date - published::date) AS min_days,
                MAX(when_inactive::date - published::date) AS max_days,
                PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY when_inactive::date - published::date)::INT AS median_days,
                ROUND(AVG(when_inactive::date - published::date), 1) AS mean_days,
                PERCENTILE_CONT(0.1) WITHIN GROUP (ORDER BY when_inactive::date - published::date)::INT AS p10,
                PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY when_inactive::date - published::date)::INT AS p25,
                PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY when_inactive::date - published::date)::INT AS p75,
                PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY when_inactive::date - published::date)::INT AS p90
            FROM silver.feed_entries
            WHERE published IS NOT NULL AND when_inactive IS NOT NULL
        """),
        con,
    )

df_duration_when_inactive.T

# %%
stats_wi = df_duration_when_inactive.iloc[0]
print(
    f"Duration (published → when_inactive): min={stats_wi['min_days']} days, "
    f"median={stats_wi['median_days']} days, mean={stats_wi['mean_days']:.1f} days, "
    f"max={stats_wi['max_days']} days. P10={stats_wi['p10']}, P90={stats_wi['p90']}."
)

# %%
with engine.connect() as con:
    df_hist_wi = pd.read_sql_query(
        text("""
            SELECT
                CASE
                    WHEN (when_inactive::date - published::date) <= 7 THEN '0-7 days'
                    WHEN (when_inactive::date - published::date) <= 30 THEN '8-30 days'
                    WHEN (when_inactive::date - published::date) <= 90 THEN '31-90 days'
                    WHEN (when_inactive::date - published::date) <= 180 THEN '91-180 days'
                    WHEN (when_inactive::date - published::date) <= 365 THEN '181-365 days'
                    ELSE '365+ days'
                END AS duration_bucket,
                COUNT(*) AS postings
            FROM silver.feed_entries
            WHERE published IS NOT NULL AND when_inactive IS NOT NULL
            GROUP BY 1
        """),
        con,
    )

bucket_order = ["0-7 days", "8-30 days", "31-90 days", "91-180 days", "181-365 days", "365+ days"]
df_hist_wi["duration_bucket"] = pd.Categorical(
    df_hist_wi["duration_bucket"], categories=bucket_order, ordered=True
)
df_hist_wi = df_hist_wi.sort_values("duration_bucket")
df_hist_wi

# %%
fig = make_subplots(
    rows=1,
    cols=2,
    subplot_titles=(
        "when_inactive vs expires",
        "Duration distribution (published → when_inactive)",
    ),
)
fig.add_trace(
    go.Bar(
        x=df_when_vs_expires["comparison"],
        y=df_when_vs_expires["postings"],
        marker_color="#9b59b6",
        text=df_when_vs_expires["postings"],
        textposition="outside",
    ),
    row=1,
    col=1,
)
fig.add_trace(
    go.Bar(
        x=df_hist_wi["duration_bucket"],
        y=df_hist_wi["postings"],
        marker_color="#3498db",
        text=df_hist_wi["postings"],
        textposition="outside",
    ),
    row=1,
    col=2,
)
fig.update_xaxes(title_text="Comparison", row=1, col=1)
fig.update_xaxes(title_text="Duration bucket", row=1, col=2, tickangle=-45)
fig.update_yaxes(title_text="Job postings", row=1, col=1)
fig.update_yaxes(title_text="Job postings", row=1, col=2)
fig.update_layout(height=400, showlegend=False)
fig.show()

# %% [markdown]
# ## 4. Far-Future Expiration Detail
#
# Breakdown of postings with year >= 2999 (e.g., 2999, 9999) — these are effectively
# "never expire" in stock logic unless when_inactive is set.

# %%
with engine.connect() as con:
    df_far_future = pd.read_sql_query(
        text("""
            SELECT
                EXTRACT(YEAR FROM expires)::INT AS expire_year,
                COUNT(*) AS postings,
                COALESCE(SUM(positioncount), 0)::BIGINT AS vacancies
            FROM silver.feed_entries
            WHERE published IS NOT NULL
              AND expires IS NOT NULL
              AND EXTRACT(YEAR FROM expires) >= 2999
            GROUP BY EXTRACT(YEAR FROM expires)
            ORDER BY expire_year
        """),
        con,
    )

df_far_future

# %% [markdown]
# ## 5. Duration Statistics (Normal Expiration Only)
#
# For postings with both `published` and `expires` defined and not far-future:
# duration = expires - published (days).

# %%
with engine.connect() as con:
    df_duration_stats = pd.read_sql_query(
        text("""
            SELECT
                MIN(expires::date - published::date) AS min_days,
                MAX(expires::date - published::date) AS max_days,
                PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY expires::date - published::date)::INT AS median_days,
                AVG(expires::date - published::date)::INT AS mean_days,
                PERCENTILE_CONT(0.1) WITHIN GROUP (ORDER BY expires::date - published::date)::INT AS p10,
                PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY expires::date - published::date)::INT AS p25,
                PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY expires::date - published::date)::INT AS p75,
                PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY expires::date - published::date)::INT AS p90
            FROM silver.feed_entries
            WHERE published IS NOT NULL
              AND expires IS NOT NULL
              AND EXTRACT(YEAR FROM expires) < 2999
        """),
        con,
    )

df_duration_stats.T

# %%
stats_row = df_duration_stats.iloc[0]
print(
    f"Duration (published → expires): min={stats_row['min_days']} days, "
    f"median={stats_row['median_days']} days, max={stats_row['max_days']} days. "
    f"P10={stats_row['p10']}, P90={stats_row['p90']}."
)

# %% [markdown]
# ## 6. Duration Distribution (Histogram)
#
# Distribution of posting duration in buckets (days).

# %%
with engine.connect() as con:
    df_hist = pd.read_sql_query(
        text("""
            SELECT
                CASE
                    WHEN (expires::date - published::date) <= 7 THEN '0-7 days'
                    WHEN (expires::date - published::date) <= 30 THEN '8-30 days'
                    WHEN (expires::date - published::date) <= 90 THEN '31-90 days'
                    WHEN (expires::date - published::date) <= 180 THEN '91-180 days'
                    WHEN (expires::date - published::date) <= 365 THEN '181-365 days'
                    ELSE '365+ days'
                END AS duration_bucket,
                COUNT(*) AS postings
            FROM silver.feed_entries
            WHERE published IS NOT NULL
              AND expires IS NOT NULL
              AND EXTRACT(YEAR FROM expires) < 2999
            GROUP BY 1
        """),
        con,
    )

bucket_order = ["0-7 days", "8-30 days", "31-90 days", "91-180 days", "181-365 days", "365+ days"]
df_hist["duration_bucket"] = pd.Categorical(
    df_hist["duration_bucket"], categories=bucket_order, ordered=True
)
df_hist = df_hist.sort_values("duration_bucket")
df_hist

# %%
fig = px.bar(
    df_hist,
    x="duration_bucket",
    y="postings",
    title="Job posting duration distribution (published → expiration)",
    labels={"duration_bucket": "Duration bucket", "postings": "Job postings"},
    color_discrete_sequence=["#3498db"],
)
fig.update_layout(height=400, showlegend=False)
fig.update_xaxes(tickangle=-45)
fig.show()

# %% [markdown]
# ## 7. Trends Over Time
#
# Median duration and share of postings with NULL/far-future expiration by month of
# publication.

# %%
with engine.connect() as con:
    df_trends = pd.read_sql_query(
        text("""
            WITH base AS (
                SELECT
                    date_trunc('month', published)::date AS month,
                    uuid,
                    published,
                    expires,
                    CASE
                        WHEN expires IS NULL THEN 'no_expiration'
                        WHEN EXTRACT(YEAR FROM expires) >= 2999 THEN 'far_future'
                        ELSE 'normal'
                    END AS expiration_type,
                    (expires::date - published::date) AS duration_days
                FROM silver.feed_entries
                WHERE published IS NOT NULL
            )
            SELECT
                month,
                COUNT(*) AS total_postings,
                COUNT(*) FILTER (WHERE expiration_type = 'no_expiration') AS no_expiration,
                COUNT(*) FILTER (WHERE expiration_type = 'far_future') AS far_future,
                COUNT(*) FILTER (WHERE expiration_type = 'normal') AS normal,
                PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY duration_days)
                    FILTER (WHERE expiration_type = 'normal') AS median_duration_days
            FROM base
            GROUP BY month
            ORDER BY month
        """),
        con,
    )

df_trends["month"] = pd.to_datetime(df_trends["month"])
df_trends["pct_no_expiration"] = (
    100 * df_trends["no_expiration"] / df_trends["total_postings"]
).round(1)
df_trends["pct_far_future"] = (
    100 * df_trends["far_future"] / df_trends["total_postings"]
).round(1)
df_trends["pct_normal"] = (100 * df_trends["normal"] / df_trends["total_postings"]).round(1)
df_trends = df_trends[df_trends["month"] >= (pd.Timestamp.now() - pd.DateOffset(months=24))]
df_trends.head(15)

# %%
fig = make_subplots(
    rows=2,
    cols=1,
    subplot_titles=(
        "Median posting duration (days) by month published",
        "Share of postings by expiration type over time",
    ),
    shared_xaxes=True,
    vertical_spacing=0.12,
)
fig.add_trace(
    go.Scatter(
        x=df_trends["month"],
        y=df_trends["median_duration_days"],
        name="Median duration (days)",
        line=dict(color="#3498db"),
    ),
    row=1,
    col=1,
)
fig.add_trace(
    go.Scatter(
        x=df_trends["month"],
        y=df_trends["pct_normal"],
        name="Normal expiration (%)",
        line=dict(color="#27ae60"),
    ),
    row=2,
    col=1,
)
fig.add_trace(
    go.Scatter(
        x=df_trends["month"],
        y=df_trends["pct_no_expiration"],
        name="No expiration (%)",
        line=dict(color="#e74c3c"),
    ),
    row=2,
    col=1,
)
fig.add_trace(
    go.Scatter(
        x=df_trends["month"],
        y=df_trends["pct_far_future"],
        name="Far-future expiration (%)",
        line=dict(color="#f39c12"),
    ),
    row=2,
    col=1,
)
fig.update_xaxes(title_text="Month published", row=2, col=1)
fig.update_yaxes(title_text="Median duration (days)", row=1, col=1)
fig.update_yaxes(title_text="Share (%)", row=2, col=1)
fig.update_layout(height=550, legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01))
fig.show()
