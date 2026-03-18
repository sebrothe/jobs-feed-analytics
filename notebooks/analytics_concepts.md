# Analytics Concepts — Job Feed Data

This document explains how to interpret and analyze job feed data in this project. It serves as a canonical reference for analysts and as a guideline for creating and developing notebooks (for both users and AI agents).

---

## 1. Disclaimer: Comparison with NAV Official Statistics

**This project's statistics may differ from NAV's official statistics.** NAV publishes monthly stock statistics (ledige stillinger) at [Ledige stillinger - nav.no](https://www.nav.no/no/nav-og-samfunn/statistikk/arbeidssokere-og-stillinger-statistikk/ledige-stillinger).

**Possible reasons for differences:**

- **Data source** — This project uses the [NAV PAM Stilling feed API](https://arbeidsplassen.nav.no); NAV's official statistics may use different sources or systems.
- **Definitions** — "Ledige stillinger" (vacant positions) in official stats may have different inclusion criteria than job postings in the feed.
- **Processing** — This project filters (e.g. Norway-only, active-only), uses `sist_endret` matching, and applies its own active-at-day logic; NAV's methodology may differ.
- **Coverage** — The feed may not include all postings NAV counts in official statistics.
- **Reference periods** — NAV uses "tilgang" (inflow) and "beholdning" (stock) with specific reference points (e.g. per virkedag); our flow/stock and reference points may not align.

**When citing or comparing:** Use this project's data for internal analysis and trends. For official figures, refer to NAV's published statistics.

---

## 2. Job Postings vs Job Vacancies

| Concept | Definition | SQL |
|---------|------------|-----|
| **Job posting** | One advertised job (one row in `silver.feed_entries`) | `COUNT(DISTINCT uuid)` |
| **Job vacancy** | Number of open positions per posting (e.g. "3 developers") | `SUM(positioncount)` or `COALESCE(SUM(positioncount), 0)` |

A **job posting** is a single advertised job — one row in the feed. A **job vacancy** (or vacant position) is the number of open positions that posting represents. One posting can advertise multiple positions (e.g. "We're hiring 3 developers"); in that case, `positioncount` is 3.

The `positioncount` field comes from `ad_content_positioncount` in the source.

---

## 3. Flow, Stock, and Reference Point

### Flow — New postings/vacancies for a period

Flow metrics count postings and positions *published* during a given day or month. The reference is the `published` date.

- **Tables:** `gold.counts_by_day`, `gold.counts_by_region_day` (flow columns: `total_job_postings`, `total_positions` / `total_vacancies`)
- **Aggregation:** `GROUP BY CAST(published AS DATE)` or `date_trunc('month', published)`

### Stock — Active postings/vacancies at a point in time

Stock metrics sum all postings and positions that were *live* on a given day. The reference is `day` (from `generate_series`). A posting is active on day x if:

- `published <= day`
- Effective end is null or on/after day: `COALESCE(when_inactive, expires) IS NULL` OR `COALESCE(when_inactive, expires) >= day`

The **effective end** uses `when_inactive` (when we observed the posting as INACTIVE in the feed) if available, otherwise `expires`. The `when_inactive` column is populated from `bronze.feed_entry_inactive_events`, which records when we first saw a posting with `status = 'INACTIVE'` in the feed pages — only for entries we have data on (i.e., that exist in bronze and were ACTIVE when we fetched them).

- **Tables:** `gold.counts_by_day`, `gold.counts_by_region_day`, `gold.keyword_occurrences_by_month` (stock columns: `active_job_postings`, `active_vacant_positions`)

### Reference point — Choosing a snapshot day for stock

Gold tables store stock *by day*. To get "stock for the month", pick a reference day (e.g. 1st, 15th, or last day of month).

**Example: last-day-of-month snapshot** (as in [analyst_gold_overview.py](analyst_gold_overview.py)):

```sql
SELECT DISTINCT ON (date_trunc('month', day)::date)
    date_trunc('month', day)::date AS month,
    active_job_postings,
    active_vacant_positions
FROM gold.counts_by_day
WHERE day >= CURRENT_DATE - INTERVAL '12 months'
ORDER BY date_trunc('month', day)::date, day DESC
```

**Alternative: mid-month (15th) reference:**

```sql
WHERE day = date_trunc('month', day)::date + INTERVAL '14 days'
```

### Flow vs Stock over time

```mermaid
flowchart LR
    subgraph Flow [Flow metrics]
        F1[Published Day 1]
        F2[Published Day 2]
        F3[Published Day 3]
    end

    subgraph Stock [Stock metrics]
        S1[Active at Day 1]
        S2[Active at Day 2]
        S3[Active at Day 3]
    end

    F1 --> S1
    F1 --> S2
    F2 --> S2
    F1 --> S3
    F2 --> S3
    F3 --> S3
```

Flow = new postings published each day. Stock = cumulative active postings at each day (published before or on that day, not yet expired).

---

## 4. Dimension Tables — In Depth

| Table | Source | Cardinality | Primary key |
|-------|--------|-------------|--------------|
| `silver.work_locations` | `ad_content_work_locations` | One row per posting | `uuid` |
| `silver.occupations` | `ad_content_occupation_categories` | One row per posting | `uuid` |
| `silver.categories` | `ad_content_category_list` | One row per posting per `category_type` | `uuid`, `category_type` |

**Fact table:** `silver.feed_entries` (uuid, sist_endret, published, expires, when_inactive, positioncount, title, description, …)

### 4.1 work_locations

- **Columns:** `uuid`, `sist_endret`, `country`, `county`, `city`, `postal_code`, `address`, `municipal`
- **Join:** `ON f.uuid = w.uuid AND f.sist_endret = w.sist_endret`
- **Filters:** `county IS NOT NULL`, `UPPER(TRIM(COALESCE(country, ''))) = 'NORGE'` for Norway-only
- **Used in:** `gold.counts_by_region_day`

### 4.2 occupations

- **Columns:** `uuid`, `sist_endret`, `level1`, `level2`
- **Join:** `ON f.uuid = o.uuid AND f.sist_endret = o.sist_endret`
- **Filters:** `level1 IS NOT NULL`, `level2 IS NOT NULL` for hierarchy analysis
- **Used in:** cross-tabulations (county × occupation)

### 4.3 categories

- **Columns:** `uuid`, `sist_endret`, `category_type`, `code`, `name`, `description`, `score`
- **Join:** `ON f.uuid = c.uuid AND f.sist_endret = c.sist_endret`
- **Filters:** `category_type IN ('ESCO', 'JANZZ', 'STYRK08')`, `name IS NOT NULL AND name != ''`
- **Category types:** ESCO (European), JANZZ, STYRK08 (Norwegian)

---

## 5. Joining Dimensions

- **Always join on** `uuid` and `sist_endret` to keep fact and dimension in sync.
- **INNER JOIN** when you want only postings with that dimension.
- **LEFT JOIN** when you want all postings, including those without dimension data.

**Multi-dimension join example** (from [analyst_silver_deep_dive.py](analyst_silver_deep_dive.py)):

```sql
FROM silver.feed_entries f
INNER JOIN silver.work_locations w ON f.uuid = w.uuid AND f.sist_endret = w.sist_endret
INNER JOIN silver.occupations o ON f.uuid = o.uuid AND f.sist_endret = o.sist_endret
WHERE w.county IS NOT NULL AND o.level1 IS NOT NULL
```

---

## 6. Quick Reference: Gold Tables

All gold tables include both flow and stock metrics where the grain allows.

| Table | Metrics | Granularity | Key columns |
|-------|---------|-------------|-------------|
| `gold.counts_by_day` | Flow + stock | Day | day, total_job_postings, total_positions (flow), active_job_postings, active_vacant_positions (stock) |
| `gold.counts_by_region_day` | Flow + stock | Day × county | day, county, total_job_postings, total_vacancies (flow), active_job_postings, active_vacant_positions (stock) |
| `gold.keyword_occurrences_by_month` | Flow + stock | Month × keyword | month, keyword, total_job_postings, total_positions (flow), active_job_postings, active_vacant_positions (stock) |

**Keyword groups** (used in analyst notebooks): Cloud Providers, Storage & Compute, Databases, Ingestion, Orchestration, Analytics & BI, Product Analytics, Data Governance, ML/AI, Infrastructure, Languages. Keywords are matched in description only via `gold.keyword_patterns`.

---

## 7. Guidelines for Notebook Development

Before creating or editing an analyst notebook:

- **Consult this document** — Use the correct metric type (flow vs stock) and terminology (job postings vs vacancies).
- **Choose the right metric** — Flow for "how many published this period"; stock for "how many were live at this point"; reference point for monthly stock snapshots.
- **Join dimensions correctly** — Always use `uuid` and `sist_endret` when joining to `silver.feed_entries`; apply standard filters (e.g. Norway-only for regions).
- **Use consistent naming** — `total_job_postings` / `total_positions` for flow; `active_job_postings` / `active_vacant_positions` for stock.
- **Document metric type** — In markdown cells, state whether the chart shows flow or stock (and which reference point if applicable).

**Notebook naming:** `{audience}_{topic}.py` (e.g. `analyst_gold_overview.py`).

---

## 8. Gold Table Design: Flow and Stock

**Guideline:** When creating gold tables, include both flow and stock metrics when the grain allows. If only one metric type is possible, explicitly mark the table.

| Scenario | Action |
|----------|--------|
| Same grain (e.g. day × county) | Prefer one table with both flow and stock columns (e.g. `total_job_postings`, `total_vacancies` for flow; `active_job_postings`, `active_vacant_positions` for stock). |
| Different grains (e.g. flow by published date vs stock by day) | Separate tables are acceptable. Document metric type in table comment or schema. |
| Only one metric possible | Mark the table with its metric type in schema DDL or documentation. |

**Existing tables** — Document metric type in the Quick Reference (section 6) and in schema comments. Tables that contain only flow or only stock should be clearly labeled.

---

For pipeline implementation details (where SQL vs Python runs, SQLAlchemy/pandas execution, when to put logic in SQL vs Python vs notebooks), see the project [README](../README.md).
