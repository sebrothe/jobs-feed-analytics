import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.sdk import task
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook

from job_skill_demand.pipeline.bootstrap_database import bootstrap_database
from job_skill_demand.pipeline.feed_ingestion import (
    ingest_feed_pages,
    ingest_feed_entries,
)
from job_skill_demand.pipeline.transformation import bronze_to_silver
from job_skill_demand.pipeline.aggregation import (
    aggregate_active_counts,
    aggregate_by_region,
    aggregate_daily_counts,
)


def _get_engine():
    hook = PostgresHook(postgres_conn_id="my_postgres")
    return hook.get_sqlalchemy_engine()


@task(task_id="bootstrap_database")
def bootstrap() -> None:
    engine = _get_engine()
    with engine.begin() as con:
        bootstrap_database(con=con)


@task(task_id="ingest_feed_pages")
def ingest_pages(
    batch_pages: int = 500,
    timeout: int = 60,
) -> None:
    engine = _get_engine()
    with engine.begin() as con:
        ingest_feed_pages(
            con=con,
            batch_pages=batch_pages,
            timeout=timeout,
        )


@task(task_id="ingest_feed_entries")
def ingest_entries(
    batch_entries: int = 1000,
    timeout: int = 60,
) -> None:
    engine = _get_engine()
    with engine.begin() as con:
        ingest_feed_entries(
            con=con,
            batch_entries=batch_entries,
            timeout=timeout,
        )


@task(task_id="process_silver_tables")
def process_silver_tables() -> None:
    engine = _get_engine()
    with engine.begin() as con:
        bronze_to_silver(con=con)


@task(task_id="process_gold_tables")
def process_gold_tables() -> None:
    engine = _get_engine()
    with engine.begin() as con:
        aggregate_daily_counts(con=con)
        aggregate_by_region(con=con)
        aggregate_active_counts(con=con)


with DAG(
    dag_id="job_skill_demand_ingest",
    start_date=datetime(2025, 1, 1),
    schedule=os.environ.get("JOBS_FEED_DAG_SCHEDULE", "@daily"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
) as dag:
    start = EmptyOperator(task_id="start")
    end = EmptyOperator(task_id="end")

    boot = bootstrap()

    pages = ingest_pages(
        batch_pages=500,
        timeout=60,
    )

    entries = ingest_entries(
        batch_entries=1000,
        timeout=60,
    )

    process_silver = process_silver_tables()

    process_gold = process_gold_tables()

    start >> boot >> pages >> entries >> process_silver >> process_gold >> end
