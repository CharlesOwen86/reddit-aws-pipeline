from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from etls.aws_orchestration import start_crawler, start_glue_job, wait_for_crawler, wait_for_glue_job
from etls.redshift_load import render_copy_sql, render_create_table_sql


def test_render_copy_sql() -> None:
    sql = render_copy_sql(
        table="reddit_posts",
        s3_uri="s3://bucket/transformed",
        iam_role_arn="arn:aws:iam::123:role/copy",
    )
    assert "COPY reddit_posts" in sql
    assert "s3://bucket/transformed/" in sql
    assert "FORMAT AS PARQUET" in sql


def test_render_copy_sql_rejects_bad_uri() -> None:
    with pytest.raises(ValueError):
        render_copy_sql(table="t", s3_uri="https://example", iam_role_arn="arn")


def test_create_table_includes_ess_updated() -> None:
    sql = render_create_table_sql("reddit_posts")
    assert "ess_updated" in sql
    assert "CREATE TABLE IF NOT EXISTS reddit_posts" in sql


def test_start_crawler_ignores_already_running() -> None:
    client = MagicMock()
    from botocore.exceptions import ClientError

    client.start_crawler.side_effect = ClientError(
        {"Error": {"Code": "CrawlerRunningException", "Message": "running"}},
        "StartCrawler",
    )
    start_crawler(client, "crawler")


def test_wait_for_crawler_ready() -> None:
    client = MagicMock()
    client.get_crawler.return_value = {"Crawler": {"State": "READY"}}
    assert wait_for_crawler(client, "crawler", timeout_seconds=1, poll_seconds=0) == "READY"


def test_glue_job_success() -> None:
    client = MagicMock()
    client.start_job_run.return_value = {"JobRunId": "jr_1"}
    client.get_job_run.return_value = {"JobRun": {"JobRunState": "SUCCEEDED"}}
    run_id = start_glue_job(client, "job", {"--SOURCE_S3": "s3://b/raw/"})
    assert run_id == "jr_1"
    assert wait_for_glue_job(client, "job", run_id, timeout_seconds=1, poll_seconds=0) == "SUCCEEDED"


def test_glue_job_failure() -> None:
    client = MagicMock()
    client.get_job_run.return_value = {
        "JobRun": {"JobRunState": "FAILED", "ErrorMessage": "boom"},
    }
    with pytest.raises(RuntimeError, match="boom"):
        wait_for_glue_job(client, "job", "jr_1", timeout_seconds=1, poll_seconds=0)
