"""Amazon MWAA DAG using AWS operators after a local extract+upload pair.

Use this graph on Managed Workflows for Apache Airflow (MWAA) once DAGs and
requirements are synced to the MWAA S3 bucket. The extract task still uses PRAW;
Glue, crawler, Athena, and Redshift steps use the Amazon provider operators.

Playlist coverage: later AWS-native orchestration on top of the Reddit pipeline.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator

try:
    from airflow.providers.amazon.aws.operators.athena import AthenaOperator
    from airflow.providers.amazon.aws.operators.glue import GlueJobOperator
    from airflow.providers.amazon.aws.operators.glue_crawler import GlueCrawlerOperator
    from airflow.providers.amazon.aws.operators.redshift_data import RedshiftDataOperator

    AMAZON_PROVIDER_AVAILABLE = True
except ImportError:  # Local compose still parses this file without the Amazon extra.
    AMAZON_PROVIDER_AVAILABLE = False

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipelines.extract_pipeline import run_extract  # noqa: E402
from pipelines.s3_pipeline import run_s3_upload  # noqa: E402

BUCKET = os.environ.get("S3_BUCKET", "your-reddit-pipeline-bucket")
RAW_PREFIX = os.environ.get("S3_RAW_PREFIX", "raw/")
TRANSFORMED_PREFIX = os.environ.get("S3_TRANSFORMED_PREFIX", "transformed/")
GLUE_JOB = os.environ.get("GLUE_JOB_NAME", "reddit-ess-transform")
GLUE_CRAWLER = os.environ.get("GLUE_CRAWLER_NAME", "reddit-transformed-crawler")
ATHENA_DB = os.environ.get("GLUE_DATABASE", "reddit_catalog")
ATHENA_OUTPUT = os.environ.get("ATHENA_OUTPUT_S3", f"s3://{BUCKET}/athena-results/")
REDSHIFT_WORKGROUP = os.environ.get("REDSHIFT_WORKGROUP", "reddit-pipeline-wg")
REDSHIFT_DATABASE = os.environ.get("REDSHIFT_DATABASE", "analytics")
REDSHIFT_TABLE = os.environ.get("REDSHIFT_TABLE", "reddit_posts")
REDSHIFT_IAM_ROLE = os.environ.get("REDSHIFT_IAM_ROLE_ARN", "")

default_args = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}


def extract_and_upload(**context) -> str:
    path = run_extract()
    uri = run_s3_upload(path)
    context["ti"].xcom_push(key="s3_uri", value=uri)
    return uri


if AMAZON_PROVIDER_AVAILABLE:
    with DAG(
        dag_id="mwaa_reddit_to_redshift",
        description="MWAA-native Reddit pipeline using Glue, Athena, and Redshift Data API",
        default_args=default_args,
        start_date=datetime(2024, 1, 1),
        schedule="@daily",
        catchup=False,
        tags=["reddit", "mwaa", "glue", "athena", "redshift"],
    ) as dag:
        land_raw = PythonOperator(
            task_id="extract_and_upload_raw",
            python_callable=extract_and_upload,
        )

        glue_job = GlueJobOperator(
            task_id="glue_ess_transform",
            job_name=GLUE_JOB,
            script_args={
                "--SOURCE_S3": f"s3://{BUCKET}/{RAW_PREFIX}",
                "--TARGET_S3": f"s3://{BUCKET}/{TRANSFORMED_PREFIX}",
            },
            wait_for_completion=True,
        )

        crawl_transformed = GlueCrawlerOperator(
            task_id="crawl_transformed",
            config={"Name": GLUE_CRAWLER},
            wait_for_completion=True,
        )

        athena_preview = AthenaOperator(
            task_id="athena_preview_transformed",
            query=f"SELECT COUNT(*) AS post_count FROM {ATHENA_DB}.reddit_transformed",
            database=ATHENA_DB,
            output_location=ATHENA_OUTPUT,
        )

        redshift_copy = RedshiftDataOperator(
            task_id="redshift_copy_parquet",
            database=REDSHIFT_DATABASE,
            workgroup_name=REDSHIFT_WORKGROUP,
            sql=[
                f"""
                CREATE TABLE IF NOT EXISTS {REDSHIFT_TABLE} (
                    id VARCHAR(32),
                    title VARCHAR(512),
                    score BIGINT,
                    num_comments BIGINT,
                    author VARCHAR(256),
                    created_utc DOUBLE PRECISION,
                    url VARCHAR(2048),
                    over_18 BOOLEAN,
                    ess_updated VARCHAR(64)
                )
                """,
                f"""
                COPY {REDSHIFT_TABLE}
                FROM 's3://{BUCKET}/{TRANSFORMED_PREFIX}'
                IAM_ROLE '{REDSHIFT_IAM_ROLE}'
                FORMAT AS PARQUET
                """,
            ],
            wait_for_completion=True,
        )

        land_raw >> glue_job >> crawl_transformed >> athena_preview >> redshift_copy
