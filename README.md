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
- **Gold**: Aggregations (e.g. counts by region).

Idempotent merges (SQL `ON CONFLICT ... DO UPDATE`), resume from latest metadata (watermark), and conditional GET for unchanged feed.

## Stack

- **Python** (3.12+, Poetry), **Postgres**, **Airflow**, **Docker**
- Run the `job_skill_demand_ingest` DAG for ingestion and transformation.

## Docker Compose

To run the full local stack (Postgres, Airflow, and supporting services):

```bash
docker compose build
docker compose up
```

Then open the Airflow UI and trigger the `job_skill_demand_ingest` DAG to ingest and transform data through bronze → silver → gold.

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
