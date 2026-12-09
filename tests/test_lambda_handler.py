from __future__ import annotations

import importlib.util
from pathlib import Path
from unittest.mock import MagicMock

import pytest


def _load_handler():
    path = Path(__file__).resolve().parents[1] / "lambda" / "s3_glue_trigger.py"
    spec = importlib.util.spec_from_file_location("s3_glue_trigger", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def trigger(monkeypatch: pytest.MonkeyPatch):
    glue = MagicMock()
    monkeypatch.setenv("GLUE_JOB_NAME", "reddit-ess-transform")
    monkeypatch.setenv("GLUE_CRAWLER_NAME", "reddit-transformed-crawler")
    monkeypatch.setenv("SOURCE_S3", "s3://bucket/raw/")
    monkeypatch.setenv("TARGET_S3", "s3://bucket/transformed/")
    monkeypatch.setattr("boto3.client", lambda *_args, **_kwargs: glue)
    module = _load_handler()
    module.glue = glue
    return module, glue


def test_handler_starts_crawler_and_job(trigger) -> None:
    module, glue = trigger
    glue.start_job_run.return_value = {"JobRunId": "jr_99"}
    event = {
        "Records": [
            {"s3": {"object": {"key": "raw/reddit_dataengineering_20240101.csv"}}},
        ]
    }
    result = module.handler(event, None)
    glue.start_crawler.assert_called_once_with(Name="reddit-transformed-crawler")
    glue.start_job_run.assert_called_once()
    args = glue.start_job_run.call_args.kwargs
    assert args["JobName"] == "reddit-ess-transform"
    assert args["Arguments"]["--SOURCE_S3"] == "s3://bucket/raw/"
    assert result["job_run_id"] == "jr_99"
    assert result["keys"] == ["raw/reddit_dataengineering_20240101.csv"]


def test_handler_tolerates_running_crawler(trigger) -> None:
    module, glue = trigger
    glue.exceptions.CrawlerRunningException = type("CrawlerRunningException", (Exception,), {})
    glue.start_crawler.side_effect = glue.exceptions.CrawlerRunningException()
    glue.start_job_run.return_value = {"JobRunId": "jr_1"}
    result = module.handler({"Records": []}, None)
    assert result["ok"] is True
    assert result["crawler_started"] is True
