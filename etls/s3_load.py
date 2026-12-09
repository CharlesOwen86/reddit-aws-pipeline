"""Create an S3 bucket if needed and upload local files with s3fs."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import boto3
import s3fs
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


def build_s3_client(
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
    return boto3.client("s3", **kwargs)


def build_s3fs(
    *,
    region: str,
    aws_access_key_id: str = "",
    aws_secret_access_key: str = "",
    aws_session_token: str = "",
) -> s3fs.S3FileSystem:
    client_kwargs: dict[str, str] = {"region_name": region}
    token = aws_session_token or None
    key = aws_access_key_id or None
    secret = aws_secret_access_key or None
    return s3fs.S3FileSystem(
        key=key,
        secret=secret,
        token=token,
        client_kwargs=client_kwargs,
    )


def ensure_bucket(client: Any, bucket: str, region: str) -> None:
    try:
        client.head_bucket(Bucket=bucket)
        logger.info("S3 bucket s3://%s already exists", bucket)
        return
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        missing = code in {"404", "NoSuchBucket"} or status == 404
        if not missing:
            logger.debug("head_bucket returned %s; attempting create", code)
    params: dict[str, Any] = {"Bucket": bucket}
    if region and region != "us-east-1":
        params["CreateBucketConfiguration"] = {"LocationConstraint": region}
    try:
        client.create_bucket(**params)
        logger.info("Created S3 bucket s3://%s in %s", bucket, region)
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        if code in {"BucketAlreadyOwnedByYou", "BucketAlreadyExists"}:
            logger.info("S3 bucket s3://%s is already present", bucket)
            return
        raise


def object_key(prefix: str, filename: str) -> str:
    clean_prefix = prefix.strip("/")
    name = Path(filename).name
    if not clean_prefix:
        return name
    return f"{clean_prefix}/{name}"


def upload_file_s3fs(
    local_path: str | Path,
    bucket: str,
    key: str,
    filesystem: s3fs.S3FileSystem,
) -> str:
    source = Path(local_path)
    if not source.is_file():
        raise FileNotFoundError(f"Cannot upload missing file: {source}")
    remote = f"{bucket}/{key.lstrip('/')}"
    filesystem.put(str(source), remote)
    uri = f"s3://{bucket}/{key.lstrip('/')}"
    logger.info("Uploaded %s -> %s via s3fs", source, uri)
    return uri
