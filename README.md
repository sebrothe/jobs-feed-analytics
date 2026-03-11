# Job Skill Demand — Data Platform

Pipeline that ingests the [NAV PAM Stilling](https://arbeidsplassen.nav.no) job feed into a Postgres-based analytics layer. Built to showcase modern data-platform concepts: idempotent writes, history storage, and watermark-based resume.

## Data source

- **API**: [NAV PAM Stilling feed](https://pam-stilling-feed.ekstern.dev.nav.no/swagger) (OpenAPI)
- Paginated feed (`/api/v1/feed`, `next_url`), conditional GET (304), Bearer auth; entry details via `/api/v1/feedentry/{entryId}`.

## Architecture

- **Bronze**: Full history — all feed pages and entry versions (active and inactive).
- **Silver**: One row per entry = *as-it-was when last ACTIVE* (latest version per entry when it had `status=ACTIVE`). Downstream gets only active-entry data.
- **Gold**: Aggregations (e.g. counts by region).

Idempotent merges (SQL `ON CONFLICT ... DO UPDATE`), resume from latest metadata (watermark), and conditional GET for unchanged feed.

## Stack

- **Python** (3.12+, Poetry), **Postgres**, **Airflow**, **Docker**
- Run: `docker-compose up`; run the `job_skill_demand_ingest` DAG for ingestion and transformation.

## Tests

```bash
poetry install --with dev
pytest
```

Unit tests run by default; integration tests: `pytest -m integration`. Coverage is enforced (see `pytest.ini` and [tests/README.md](tests/README.md)).
