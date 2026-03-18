# Job Skill Demand — Analytics Data Platform

[![Tests](https://github.com/sebrothe/jobs-feed-analytics/actions/workflows/tests.yml/badge.svg)](https://github.com/sebrothe/jobs-feed-analytics/actions/workflows/tests.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)
![Airflow 3.1](https://img.shields.io/badge/Airflow-3.1-017CEE?logo=apacheairflow&logoColor=white)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

A production-grade data pipeline that ingests Norway's public job feed ([NAV PAM Stilling](https://arbeidsplassen.nav.no)) into a Postgres-based analytics layer. Built to demonstrate modern data engineering practices: medallion architecture, idempotent pipelines, incremental processing, and robust observability.

| Layer | Technology |
|-------|------------|
| Language | Python 3.12+ |
| Dependencies | Poetry |
| Orchestration | Apache Airflow 3.1 (LocalExecutor) |
| Storage | PostgreSQL 16 |
| Containerization | Docker Compose |
| Testing | pytest, 80% min coverage |
| Quality | Black, Ruff, mypy, pre-commit |
| CI/CD | GitHub Actions |

---

## Why This Project?

This platform showcases **end-to-end data engineering** — from raw API ingestion through curated analytics. It reflects real-world concerns: handling paginated external APIs, preserving full history, avoiding redundant fetches, and delivering actionable insights for job market analysis.

---

## Data Engineering Highlights

| Practice | Implementation |
|----------|----------------|
| **Medallion architecture** | Bronze (raw history) → Silver (curated, active-only) → Gold (aggregated metrics) |
| **Idempotent writes** | SQL `ON CONFLICT ... DO UPDATE` for safe re-runs and backfills |
| **Incremental processing** | Watermark-based resume; conditional GET (304) to skip unchanged pages |
| **Schema design** | Fact and dimension tables; unnesting semistructured JSON into relational models |
| **Flow vs stock metrics** | Published counts (flow) and active-at-day counts (stock) for accurate trend analysis |
| **Testability** | Unit and integration tests; 80% coverage enforced; nox + pre-commit |
| **Operational readiness** | Airflow DAGs, Docker Compose, CI/CD (GitHub Actions), type hints (mypy) |

---

## Data Flow

```
NAV PAM Stilling API
        │
        ▼
┌───────────────┐    Conditional GET (304), Bearer auth,
│  Feed Crawl   │    paginated with watermark resume
└───────┬───────┘
        │
        ▼
┌───────────────┐    Full history — every page, every entry version
│    BRONZE     │    ON CONFLICT (uuid, sist_endret) DO UPDATE
│  (raw store)  │    feed_pages_and_items, feed_entries_and_ad_content
└───────┬───────┘
        │
        ▼
┌───────────────┐    Latest ACTIVE version per entry
│    SILVER     │    Dimension tables unnested from JSON:
│  (curated)    │    work_locations, occupations, categories
└───────┬───────┘
        │
        ▼
┌───────────────┐    Flow metrics (published per day/month)
│     GOLD      │    Stock metrics (active openings per day)
│ (aggregated)  │    Keyword trends (11 category groups by day)
└───────────────┘    Regional breakdowns
        │
        ▼
   Notebooks / Dashboards (Plotly)
```

---

## Architecture

### Data Source

- **API**: [NAV PAM Stilling feed](https://pam-stilling-feed.ekstern.dev.nav.no/swagger) (OpenAPI)
- Paginated feed (`/api/v1/feed`, `next_url`), conditional GET (304), Bearer auth; entry details via `/api/v1/feedentry/{entryId}`.

### Bronze Layer

Full history — all feed pages and entry versions (active and inactive). Raw data preserved for auditability and reprocessing. `bronze.feed_entry_inactive_events` records when we first observed a posting as INACTIVE in the feed (uuid, sist_endret).

### Silver Layer

One row per entry = *as-it-was when last ACTIVE* (latest version per entry when it had `status=ACTIVE`). Downstream gets only active-entry data. Dimension tables derived from nested JSON:

- `silver.feed_entries`: flat fact table for active job postings; `when_inactive` (from bronze) overrides `expires` for stock logic when set
- `silver.work_locations`: un-nested `ad_content_work_locations` (one row per location per posting)
- `silver.occupations`: un-nested `ad_content_occupation_categories`
- `silver.categories`: un-nested `ad_content_category_list` (ESCO/JANZZ/STYRK taxonomies)

Dimension tables are built by unnesting semistructured columns in pandas, registering temp tables, and executing merge SQL (`INSERT ... ON CONFLICT`).

### Gold Layer

Aggregations for analytics and dashboards:

- **Flow + stock metrics** (by day): `gold.counts_by_day` — job postings and positions *published* each day (flow) and *active* each day (stock)
- **Flow + stock by region**: `gold.counts_by_region_day` — same metrics by day and county
- **Keyword analytics**: `gold.keyword_occurrences_by_month` — flow and stock counts of postings mentioning keywords in description (via `gold.keyword_patterns`), grouped by: Cloud Providers, Storage & Compute, Databases, Ingestion, Orchestration, Analytics & BI, Product Analytics, Data Governance, ML/AI, Infrastructure, Languages

---

## Pipeline Implementation: SQL vs Python

Transformations are split between SQL and Python:

| Layer | SQL | Python (pipeline) |
|-------|-----|-------------------|
| Bronze → Silver | `populate_feed_entry_inactive_events.sql`, `feed_entries.sql` (fact), merge SQL for dimension upserts | Semistructured JSON unnesting (`_create_dim_table_from_semistructured`), ACTIVE filtering, deduplication, column normalization (camelCase → snake_case) |
| Silver → Gold | All aggregation SQL (`counts_by_day`, `counts_by_region_day`, `keyword_occurrences_by_month`) | Executes stored SQL |

**SQL** — Fact extraction, dimension merges, all gold aggregations. Best for relational operations: joins, filters, GROUP BY. Logic lives in `src/job_skill_demand/sql/`.

**Python** — Transformation logic that SQL handles poorly: parsing semistructured string representations of nested JSON, unnesting into flat rows. Pandas allows more complex data reshaping than SQL when the source format is irregular (e.g. API responses with embedded dicts-in-list strings). Also: API calls, ACTIVE filtering, deduplication, and column normalization (camelCase → snake_case).

**Guideline:** Aggregations, joins, filters → SQL. Semistructured/nested parsing → Python (pandas). API calls → Python. New gold metric → add SQL file, call from `aggregation.py`. If it belongs in a gold table and will be reused, put it in SQL; if it involves complex parsing of irregular data, use Python/pandas.

### How Python Executes SQL (SQLAlchemy + pandas)

The pipeline uses **SQLAlchemy** for database connections and execution, and **pandas** for data exchange:

- **Stored SQL execution** — SQL files in `src/job_skill_demand/sql/` are read and executed via `con.execute(text(sql_content))`. Parameter binding (e.g. `:schema`, `:table`) is supported for templates.
- **DataFrame → database** — Pandas `df.to_sql()` registers a DataFrame as a temporary table. The pipeline stages data in a temp table, then runs a merge SQL template that `INSERT ... SELECT` or `INSERT ... ON CONFLICT` from the temp table into the target.
- **Database → DataFrame** — `pd.read_sql_table()` or `pd.read_sql_query()` loads tables or query results into DataFrames for Python-side transformation (e.g. loading bronze, filtering ACTIVE, unnesting nested columns).

SQL logic stays in SQL files; Python orchestrates execution and bridges between pandas (for complex reshaping) and the database (for relational operations and persistence).

---

## sist_endret Matching (Feed vs Entry Timestamps)

The NAV feed exposes timestamps for when an entry was last changed both on the page level and on the entry detail level. Empirically these differ by a small, systemic delay (~10–15 seconds) due to propagation.

To avoid redundant HTTP calls while never missing true content changes, the pipeline uses a tolerant matching strategy:

- `select_entries_to_fetch.sql` selects the latest ACTIVE entry per UUID from `bronze.feed_pages_and_items`
- Left joins to `bronze.feed_entries_and_ad_content` on uuid and a 30-second window on `sist_endret`
- Entries are treated as already ingested if a near-match exists: `ABS(EXTRACT(EPOCH FROM (fe.sist_endret - lae.sist_endret))) < 30`
- Only entries with no such near-match are fetched again from the entry API

The 30-second window was chosen after inspecting the distribution of differences using `diagnostic_compare_sist_endret.sql`. Historical precision is preserved: bronze tables and `ON CONFLICT (uuid, sist_endret)` keys still use exact timestamps.

---

## AI-Assisted Development

This project was developed with AI coding agents (Cursor) as part of the engineering workflow. Project conventions (.cursor/rules, AGENTS.md) guide agents toward idiomatic, maintainable code.

Architecture, data modeling, and quality standards still require human oversight; agents make it possible to implement them faster and explore more alternatives.

This project is an example of that workflow in practice.

---

## Pipeline (Airflow DAG)

```
start → bootstrap_database → ingest_feed_pages → ingest_feed_entries
     → process_silver_tables → process_gold_tables → end
```

- **Schedule**: `@daily` (configurable via `JOBS_FEED_DAG_SCHEDULE`)
- **Retries**: 2 per task, 5-minute delay
- **Concurrency**: `max_active_runs=1` to prevent overlapping ingestion

---

## Quick Start

```bash
docker compose build
docker compose up
```

Then open the Airflow UI and trigger the `job_skill_demand_ingest` DAG to ingest and transform data through bronze → silver → gold.

---

## Notebooks

Notebooks live in `notebooks/` as Python scripts (`.py`) for version control, using [Jupytext](https://jupytext.readthedocs.io/) with the `py:percent` format. Naming convention: `{audience}_{topic}.py`.

**Analytics reference:** See [notebooks/analytics_concepts.md](notebooks/analytics_concepts.md) for how to interpret the data (job postings vs vacancies, flow vs stock, reference points, dimension tables, joins, filters) and guidelines for creating analyst notebooks.

| Notebook | Audience | Purpose |
|----------|----------|---------|
| `analyst_gold_overview.py` | Analysts | High-level visualization of aggregated job market data. Flow and stock metrics, regional distribution, keyword trends by category (grouped bar charts). |
| `analyst_silver_explorer.py` | Analysts | Exploratory analysis of the silver layer — data shape, coverage, and basic patterns. |
| `analyst_silver_deep_dive.py` | Analysts | In-depth analytics — job market dynamics, geographic patterns, occupation demand, skill taxonomy usage. |
| `admin_db_operations.py` | Platform admins | Schema bootstrap, DDL refresh, and server checks. |
| `dev_api_debugging.py` | Developers | Conditional request headers, API comparison, and diagnostic queries. |

**Workflow:** Edit the `.py` files directly. JupyterLab renders them as notebooks via Jupytext; VS Code users can use the Python Interactive Window or [vscode-jupytext-sync](https://github.com/caenrigen/vscode-jupytext-sync).

**Prerequisites:** Run the stack (Docker Compose) and ingest data via the DAG. Notebooks connect to Postgres at `localhost:55432` by default.

---

## Scheduled Triggers

The Airflow scheduler runs the DAG daily (`@daily`), matching NAV's feed update frequency. DAGs are paused at creation — unpause in the Airflow UI before the first run. For one-off runs, use **Trigger DAG** in the Airflow UI.

---

## Tests & Quality

Run tests via [nox](https://nox.thea.codes/) (recommended):

```bash
poetry install --with dev
nox -s coverage
```

Unit tests run by default; integration tests: `nox -s coverage -- -m integration`. Coverage is enforced (see [tests/README.md](tests/README.md)).

| Session | Command | Purpose |
|---------|---------|---------|
| `coverage` | `nox -s coverage` | pytest with 80% coverage |
| `black` | `nox -s black` | Format code |
| `lint` | `nox -s lint` | Ruff linting |
| `type_check` | `nox -s type_check` | mypy |

```bash
nox -l              # list available sessions
nox -s coverage     # run tests with coverage
nox -s black        # format code
nox -s lint         # run Ruff
nox -s type_check   # run mypy
```

---

## Project Structure

```
pit/
├── dags/                        # Airflow DAG definitions
│   └── jobs_feed_dag.py
├── src/job_skill_demand/
│   ├── functions/               # Reusable building blocks
│   │   ├── api.py               #   HTTP client, auth, conditional GET
│   │   ├── database.py          #   SQL execution, merge helpers
│   │   └── transform.py        #   Column normalization, JSON unnesting
│   ├── pipeline/                # Orchestration-level logic
│   │   ├── bootstrap_database.py
│   │   ├── feed_ingestion.py
│   │   ├── transformation.py
│   │   └── aggregation.py
│   ├── schema/                  # DDL organized by layer
│   │   ├── bronze/
│   │   ├── silver/
│   │   └── gold/
│   ├── sql/                     # Transformation and merge SQL
│   └── utils/                   # Paths, SQL loader, timestamps
├── tests/                       # Unit + integration tests
├── notebooks/                   # Jupytext .py notebooks
├── docker-compose.yaml          # Full local stack
├── Dockerfile                   # Airflow image with project deps
├── noxfile.py                   # Test, lint, format, type-check
└── pyproject.toml               # Poetry config
```
