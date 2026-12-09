from __future__ import annotations

from unittest.mock import MagicMock

import boto3
import pytest
from moto import mock_aws

from etls.s3_load import ensure_bucket, object_key, upload_file_s3fs


@mock_aws
def test_ensure_bucket_creates_in_us_east_1() -> None:
    client = boto3.client("s3", region_name="us-east-1")
    ensure_bucket(client, "reddit-pipeline-test", "us-east-1")
    buckets = [item["Name"] for item in client.list_buckets()["Buckets"]]
    assert "reddit-pipeline-test" in buckets
    ensure_bucket(client, "reddit-pipeline-test", "us-east-1")


def test_object_key_joins_prefix() -> None:
    assert object_key("raw/", "reddit.csv") == "raw/reddit.csv"
    assert object_key("/raw", "nested/reddit.csv") == "raw/reddit.csv"


def test_upload_file_s3fs(tmp_path) -> None:
    local = tmp_path / "reddit.csv"
    local.write_text("id\n1\n", encoding="utf-8")
    fs = MagicMock()
    uri = upload_file_s3fs(local, "my-bucket", "raw/reddit.csv", fs)
    fs.put.assert_called_once_with(str(local), "my-bucket/raw/reddit.csv")
    assert uri == "s3://my-bucket/raw/reddit.csv"


def test_upload_missing_file_raises(tmp_path) -> None:
    with pytest.raises(FileNotFoundError):
        upload_file_s3fs(tmp_path / "missing.csv", "bucket", "raw/x.csv", MagicMock())
