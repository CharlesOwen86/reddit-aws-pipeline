"""Start Glue crawlers/jobs and wait for completion using boto3."""

from __future__ import annotations

import logging
import time
from typing import Any

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

_CRAWLER_READY = {"READY", "STOPPING"}
_JOB_DONE = {"SUCCEEDED", "FAILED", "STOPPED", "TIMEOUT", "ERROR"}


def build_glue_client(
    *,
    region: str,
    aws_access_key_id: str = "",
    aws_secret_access_key: str = "",
    aws_session_token: str = "",
) -> Any:
    kwargs: dict[str, str] = {"region_name": region}
    if aws_access_key_id and aws_secret_access_key:
        kwargs["aws_access_key_id"] = aws_access_key_id
        kwargs["aws_secret_access_key"] = aws_secret_access_key
        if aws_session_token:
            kwargs["aws_session_token"] = aws_session_token
    return boto3.client("glue", **kwargs)


def start_crawler(client: Any, crawler_name: str) -> None:
    try:
        client.start_crawler(Name=crawler_name)
        logger.info("Started Glue crawler %s", crawler_name)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code == "CrawlerRunningException":
            logger.info("Glue crawler %s is already running", crawler_name)
            return
        raise


def wait_for_crawler(client: Any, crawler_name: str, *, timeout_seconds: int = 900, poll_seconds: int = 15) -> str:
    deadline = time.monotonic() + timeout_seconds
    state = "UNKNOWN"
    while time.monotonic() < deadline:
        response = client.get_crawler(Name=crawler_name)
        state = response["Crawler"]["State"]
        if state in _CRAWLER_READY:
            logger.info("Glue crawler %s is %s", crawler_name, state)
            return state
        time.sleep(poll_seconds)
    raise TimeoutError(f"Glue crawler {crawler_name} did not finish (last state={state})")


def start_glue_job(
    client: Any,
    job_name: str,
    arguments: dict[str, str] | None = None,
) -> str:
    payload: dict[str, Any] = {"JobName": job_name}
    if arguments:
        payload["Arguments"] = arguments
    response = client.start_job_run(**payload)
    run_id = response["JobRunId"]
    logger.info("Started Glue job %s run %s", job_name, run_id)
    return run_id


def wait_for_glue_job(
    client: Any,
    job_name: str,
    run_id: str,
    *,
    timeout_seconds: int = 1800,
    poll_seconds: int = 20,
) -> str:
    deadline = time.monotonic() + timeout_seconds
    state = "UNKNOWN"
    while time.monotonic() < deadline:
        response = client.get_job_run(JobName=job_name, RunId=run_id)
        state = response["JobRun"]["JobRunState"]
        if state in _JOB_DONE:
            if state != "SUCCEEDED":
                error = response["JobRun"].get("ErrorMessage", "")
                raise RuntimeError(f"Glue job {job_name} ended {state}: {error}")
            logger.info("Glue job %s succeeded", job_name)
            return state
        time.sleep(poll_seconds)
    raise TimeoutError(f"Glue job {job_name} run {run_id} did not finish (last state={state})")
