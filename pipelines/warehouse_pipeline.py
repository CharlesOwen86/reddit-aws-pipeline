"""Trigger Glue, then COPY transformed Parquet into Redshift Serverless."""

from __future__ import annotations

import argparse
import logging

from etls.aws_orchestration import (
    build_glue_client,
    start_crawler,
    start_glue_job,
    wait_for_crawler,
    wait_for_glue_job,
)
from etls.redshift_load import execute_statements, render_copy_sql, render_create_table_sql
from utils.config import Settings, load_settings

logger = logging.getLogger(__name__)


def run_glue_transform(*, settings: Settings | None = None, wait: bool = True) -> str:
    cfg = settings or load_settings()
    aws = cfg.aws
    client = build_glue_client(
        region=aws.region,
        aws_access_key_id=aws.access_key_id,
        aws_secret_access_key=aws.secret_access_key,
        aws_session_token=aws.session_token,
    )
    source = f"s3://{aws.s3_bucket}/{aws.s3_raw_prefix}"
    target = f"s3://{aws.s3_bucket}/{aws.s3_transformed_prefix}"
    run_id = start_glue_job(
        client,
        aws.glue_job_name,
        arguments={
            "--SOURCE_S3": source,
            "--TARGET_S3": target,
        },
    )
    if wait:
        wait_for_glue_job(client, aws.glue_job_name, run_id)
    return run_id


def run_crawler(*, settings: Settings | None = None, wait: bool = True) -> str:
    cfg = settings or load_settings()
    aws = cfg.aws
    client = build_glue_client(
        region=aws.region,
        aws_access_key_id=aws.access_key_id,
        aws_secret_access_key=aws.secret_access_key,
        aws_session_token=aws.session_token,
    )
    start_crawler(client, aws.glue_crawler_name)
    if wait:
        return wait_for_crawler(client, aws.glue_crawler_name)
    return "STARTED"


def run_redshift_copy(*, settings: Settings | None = None) -> list[str]:
    cfg = settings or load_settings()
    aws = cfg.aws
    rs = cfg.redshift
    s3_uri = f"s3://{aws.s3_bucket}/{aws.s3_transformed_prefix}"
    sqls = [
        render_create_table_sql(rs.table),
        render_copy_sql(table=rs.table, s3_uri=s3_uri, iam_role_arn=rs.iam_role_arn),
    ]
    return execute_statements(
        database=rs.database,
        sqls=sqls,
        workgroup=rs.workgroup,
        region=aws.region,
        aws_access_key_id=aws.access_key_id,
        aws_secret_access_key=aws.secret_access_key,
        aws_session_token=aws.session_token,
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Run Glue + Redshift warehouse steps")
    parser.add_argument("step", choices=["glue", "crawler", "redshift", "all"])
    args = parser.parse_args()
    if args.step in {"glue", "all"}:
        print("glue", run_glue_transform())
    if args.step in {"crawler", "all"}:
        print("crawler", run_crawler())
    if args.step in {"redshift", "all"}:
        print("redshift", run_redshift_copy())


if __name__ == "__main__":
    main()
