"""Upload a local CSV to s3://<bucket>/raw/ using s3fs."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from etls.s3_load import build_s3_client, build_s3fs, ensure_bucket, object_key, upload_file_s3fs
from utils.config import Settings, load_settings

logger = logging.getLogger(__name__)


def run_s3_upload(
    file_path: str,
    *,
    settings: Settings | None = None,
) -> str:
    cfg = settings or load_settings()
    aws = cfg.aws
    if not aws.s3_bucket:
        raise ValueError("S3 bucket is not configured (S3_BUCKET / [aws] s3_bucket)")
    local = Path(file_path)
    client = build_s3_client(
        region=aws.region,
        aws_access_key_id=aws.access_key_id,
        aws_secret_access_key=aws.secret_access_key,
        aws_session_token=aws.session_token,
    )
    ensure_bucket(client, aws.s3_bucket, aws.region)
    fs = build_s3fs(
        region=aws.region,
        aws_access_key_id=aws.access_key_id,
        aws_secret_access_key=aws.secret_access_key,
        aws_session_token=aws.session_token,
    )
    key = object_key(aws.s3_raw_prefix, local.name)
    return upload_file_s3fs(local, aws.s3_bucket, key, fs)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Upload a CSV to S3 raw/")
    parser.add_argument("file_path")
    args = parser.parse_args()
    print(run_s3_upload(args.file_path))


if __name__ == "__main__":
    main()
