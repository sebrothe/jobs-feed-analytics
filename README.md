# Job Skill Demand — Data Platform

Pipeline that ingests the [NAV PAM Stilling](https://arbeidsplassen.nav.no) job feed into a Postgres-based analytics layer. Built to showcase modern data-platform concepts: idempotent writes, history storage, and watermark-based resume.

## Data source

- **API**: [NAV PAM Stilling feed](https://pam-stilling-feed.ekstern.dev.nav.no/swagger) (OpenAPI)
- Paginated feed (`/api/v1/feed`, `next_url`), conditional GET (304), Bearer auth; entry details via `/api/v1/feedentry/{entryId}`.

## Architecture

- **Bronze**: Full history — all feed pages and entry versions (active and inactive).
- **Silver**: One row per entry = *as-it-was when last ACTIVE* (latest version per entry when it had `status=ACTIVE`). Downstream gets only active-entry data. The silver layer also contains dimension tables derived from nested JSON in the feed:
  - `silver.feed_entries`: flat fact table for active job postings, populated by `src/job_skill_demand/sql/feed_entries.sql`.
  - `silver.work_locations`: un-nested `ad_content_work_locations` (one row per location per posting).
  - `silver.occupations`: un-nested `ad_content_occupation_categories` (one row per occupation per posting).
  - `silver.categories`: un-nested `ad_content_category_list` (ESCO/JANZZ/STYRK categories per posting).

  Dimension tables are built by:
  - Unnesting the semistructured columns in pandas via `_create_dim_table_from_semistructured`.
  - Registering the resulting DataFrames as temporary tables with `_register_temp_table`.
  - Executing merge SQL files (`work_locations_merge.sql`, `occupations_merge.sql`, `categories_merge.sql`) to `INSERT ... ON CONFLICT` into the silver schema.
- **Gold**: Aggregations for analytics and dashboards:
  - **Flow metrics** (by published date): `gold.aggregated_counts`, `gold.counts_by_region` — job postings and positions *published* during each day/month.
  - **Stock metrics** (active at month x): `gold.active_counts_by_month`, `gold.active_counts_by_region_month` — postings and vacant positions that were *live/open* during each month (published before end of month, not yet expired at start of month).
  - **Keyword analytics**: `gold.keyword_occurrences_by_month` — counts of active postings mentioning AI terms (AI, KI, Kunstig intelligens), cloud platforms (Databricks, Azure, AWS, GCP, Snowflake), or tools/skills (dbt, SQL, Python, ETL, ELT) in title or description, by month.

Idempotent merges (SQL `ON CONFLICT ... DO UPDATE`), resume from latest metadata (watermark), and conditional GET for unchanged feed.

## sist_endret matching between feed pages and entries
The NAV feed exposes timestamps for when an entry was last changed both on the page level and on the entry detail level:
- Page level: _feed_entry_sist_endret in bronze.feed_pages_and_items
- Entry level: sist_endret in bronze.feed_entries_and_ad_content

Empirically these two timestamps differ by a small, systemic delay (typically around 10–15 seconds) due to how the feed pages and the entry endpoint are updated and propagated.

To avoid redundant HTTP calls while never missing true content changes, the pipeline uses a tolerant matching strategy when deciding which entries still need to be fetched:

- src/job_skill_demand/sql/select_entries_to_fetch.sql selects the latest ACTIVE entry per UUID from bronze.feed_pages_and_items.
- It then left joins to bronze.feed_entries_and_ad_content on uuid and a small time window on sist_endret. Entries are treated as already ingested if there exists a row where:
```sql
ABS(EXTRACT(EPOCH FROM (fe.sist_endret - lae.sist_endret))) < 30
```
- Only entries with no such near-match are fetched again from the entry API.

This 30‑second window was chosen after inspecting the distribution of differences between the page and entry timestamps using src/job_skill_demand/sql/diagnostic_compare_sist_endret.sql in the development notebook. The window comfortably covers the observed systemic skew while being small relative to real content edits (which occur on the order of minutes or more). Historical precision is preserved: the bronze table and the ON CONFLICT (uuid, sist_endret) keys still use exact timestamps.

## Stack

- **Python** (3.12+, Poetry), **Postgres**, **Airflow**, **Docker**
- Run the `job_skill_demand_ingest` DAG for ingestion and transformation.

## Notebooks

Notebooks live in `notebooks/` as Python scripts (`.py`) for version control, using [Jupytext](https://jupytext.readthedocs.io/) with the `py:percent` format. Naming convention: `{audience}_{topic}.py` (e.g. `analyst_gold_overview`, `admin_db_operations`, `dev_api_debugging`).

| Notebook | Audience | Purpose |
|---------|----------|---------|
| `analyst_gold_overview.py` | Analysts | High-level visualization of aggregated job market data. Monthly aggregation, last 12 months. Flow metrics (published) and stock metrics (active at month x). |
| `analyst_silver_explorer.py` | Analysts | Exploratory analysis of the silver layer — data shape, coverage, and basic patterns. |
| `analyst_silver_deep_dive.py` | Analysts | In-depth analytics on silver — job market dynamics, geographic patterns, occupation demand, and skill taxonomy usage. |
| `admin_db_operations.py` | Platform admins | Schema bootstrap, DDL refresh, and server checks. |
| `dev_api_debugging.py` | Developers | Conditional request headers, API comparison, and diagnostic queries. |

**Analyst gold overview structure** — sections in `analyst_gold_overview.py`:

1. Active job postings and vacant positions (stock metrics)
2. Monthly job market trends — published (flow metrics), with flow vs stock comparison
3. Regional distribution (published) and regional active postings (latest month)
4. Norway map by fylke
5. Summary statistics (flow and stock metrics)
6. Keyword trends in job descriptions — cloud platforms and skills (incl. AI) time series, stock metrics

**Workflow:** Edit the `.py` files directly. To run as notebooks:

- **JupyterLab**: Open a `.py` file — Jupytext renders it as a notebook; edits save back to `.py`.
- **VS Code**: Use the Python Interactive Window (Run Cell on `# %%` blocks) or install the [vscode-jupytext-sync](https://github.com/caenrigen/vscode-jupytext-sync) extension for paired sync.

**Prerequisites:** Run the stack (Docker Compose) and ingest data via the DAG before using notebooks. Notebooks connect to Postgres at `localhost:55432` by default.

## Docker Compose

To run the full local stack (Postgres, Airflow, and supporting services):

```bash
docker compose build
docker compose up
```

Then open the Airflow UI and trigger the `job_skill_demand_ingest` DAG to ingest and transform data through bronze → silver → gold.

## Scheduled triggers

The Airflow scheduler runs the DAG daily (`@daily`), which matches how often NAV's feed updates. DAGs are paused at creation — unpause in the Airflow UI before the first run.

For one-off runs, use **Trigger DAG** in the Airflow UI.

## Tests

```bash
poetry install --with dev
pytest
```

Unit tests run by default; integration tests: `pytest -m integration`. Coverage is enforced (see `pytest.ini` and [tests/README.md](tests/README.md)).

## Nox sessions

This project also provides [nox](https://nox.thea.codes/) sessions to run the test and lint suites consistently:

```bash
poetry install --with dev
nox
```

By default, the configured sessions include:

- `tests`: run the pytest test suite (including markers and coverage rules defined in `pytest.ini`).
- `lint`: run linters/formatters (e.g. Ruff/black/isort) over the `src/` and `tests/` packages.

You can list and run sessions explicitly with:

```bash
nox -l           # list available sessions
nox -s tests     # run only the test session
nox -s lint      # run only the lint session
```
