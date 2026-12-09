"""Event-driven path: S3 ObjectCreated on raw/ starts Glue crawler + job.

Wired by Terraform as an S3 notification target. Later playlist stacks that
use S3 -> Lambda -> Glue -> Athena are covered by this handler plus Athena
queries against the crawled transformed prefix.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any
from urllib.parse import unquote_plus

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

glue = boto3.client("glue")


def _object_key(record: dict[str, Any]) -> str:
    return unquote_plus(record.get("s3", {}).get("object", {}).get("key", ""))


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    job_name = os.environ["GLUE_JOB_NAME"]
    crawler_name = os.environ.get("GLUE_CRAWLER_NAME", "")
    source = os.environ.get("SOURCE_S3", "")
    target = os.environ.get("TARGET_S3", "")
    keys = [_object_key(record) for record in event.get("Records", [])]
    logger.info("S3 event keys=%s", keys)

    crawler_started = False
    if crawler_name:
        try:
            glue.start_crawler(Name=crawler_name)
            crawler_started = True
        except glue.exceptions.CrawlerRunningException:
            logger.info("Crawler %s already running", crawler_name)
            crawler_started = True

    arguments: dict[str, str] = {}
    if source:
        arguments["--SOURCE_S3"] = source
    if target:
        arguments["--TARGET_S3"] = target
    start_kwargs: dict[str, Any] = {"JobName": job_name}
    if arguments:
        start_kwargs["Arguments"] = arguments
    response = glue.start_job_run(**start_kwargs)
    run_id = response["JobRunId"]
    logger.info("Started Glue job %s run %s", job_name, run_id)
    return {
        "ok": True,
        "keys": keys,
        "crawler_started": crawler_started,
        "job_run_id": run_id,
        "body": json.dumps({"job_run_id": run_id}),
    }
