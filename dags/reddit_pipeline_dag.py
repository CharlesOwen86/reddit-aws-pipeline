"""Local Celery-executor DAG: Reddit -> CSV -> S3 -> Glue -> crawler -> Redshift."""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from etls.reddit_extract import default_output_name  # noqa: E402
from pipelines.extract_pipeline import run_extract  # noqa: E402
from pipelines.s3_pipeline import run_s3_upload  # noqa: E402
from pipelines.warehouse_pipeline import run_crawler, run_glue_transform, run_redshift_copy  # noqa: E402
from utils.config import load_settings  # noqa: E402

default_args = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}


def _file_name(**context) -> str:
    settings = load_settings()
    logical = context.get("logical_date") or context.get("execution_date")
    when = logical if isinstance(logical, datetime) else datetime.now(UTC)
    return default_output_name(settings.reddit.subreddit, when)


def extract_task(**context) -> str:
    name = _file_name(**context)
    path = run_extract(name)
    context["ti"].xcom_push(key="csv_path", value=path)
    context["ti"].xcom_push(key="file_name", value=name)
    return path


def upload_task(**context) -> str:
    path = context["ti"].xcom_pull(task_ids="extract_reddit_posts", key="csv_path")
    return run_s3_upload(path)


def glue_task(**_context) -> str:
    return run_glue_transform()


def crawler_task(**_context) -> str:
    return run_crawler()


def redshift_task(**_context) -> list[str]:
    return run_redshift_copy()


with DAG(
    dag_id="reddit_to_redshift_pipeline",
    description="Extract Reddit posts, land on S3, transform with Glue, load Redshift",
    default_args=default_args,
    start_date=datetime(2024, 1, 1),
    schedule="@daily",
    catchup=False,
    tags=["reddit", "aws", "glue", "redshift"],
) as dag:
    extract = PythonOperator(
        task_id="extract_reddit_posts",
        python_callable=extract_task,
    )
    upload = PythonOperator(
        task_id="upload_raw_csv_to_s3",
        python_callable=upload_task,
    )
    glue = PythonOperator(
        task_id="run_glue_ess_transform",
        python_callable=glue_task,
    )
    crawl = PythonOperator(
        task_id="run_glue_crawler",
        python_callable=crawler_task,
    )
    warehouse = PythonOperator(
        task_id="copy_to_redshift",
        python_callable=redshift_task,
    )

    extract >> upload >> glue >> crawl >> warehouse
