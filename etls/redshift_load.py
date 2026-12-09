"""Load Glue-transformed Parquet from S3 into Redshift Serverless via COPY."""

from __future__ import annotations

import logging
from typing import Any

import boto3

logger = logging.getLogger(__name__)

COPY_SQL = """
COPY {table}
FROM '{s3_uri}'
IAM_ROLE '{iam_role_arn}'
FORMAT AS PARQUET;
"""

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS {table} (
    id            VARCHAR(32),
    title         VARCHAR(512),
    score         BIGINT,
    num_comments  BIGINT,
    author        VARCHAR(256),
    created_utc   DOUBLE PRECISION,
    url           VARCHAR(2048),
    over_18       BOOLEAN,
    ess_updated   VARCHAR(64)
);
"""


def render_copy_sql(*, table: str, s3_uri: str, iam_role_arn: str) -> str:
    if not s3_uri.startswith("s3://"):
        raise ValueError("s3_uri must start with s3://")
    if not iam_role_arn:
        raise ValueError("Redshift COPY requires an IAM role ARN")
    return COPY_SQL.format(table=table, s3_uri=s3_uri.rstrip("/") + "/", iam_role_arn=iam_role_arn).strip()


def render_create_table_sql(table: str) -> str:
    return CREATE_TABLE_SQL.format(table=table).strip()


def execute_statements(
    *,
    database: str,
    sqls: list[str],
    workgroup: str | None = None,
    cluster_identifier: str | None = None,
    region: str = "us-east-1",
    aws_access_key_id: str = "",
    aws_secret_access_key: str = "",
    aws_session_token: str = "",
) -> list[str]:
    """Run SQL through the Redshift Data API (Serverless workgroup or provisioned cluster)."""
    kwargs: dict[str, str] = {"region_name": region}
    if aws_access_key_id and aws_secret_access_key:
        kwargs["aws_access_key_id"] = aws_access_key_id
        kwargs["aws_secret_access_key"] = aws_secret_access_key
        if aws_session_token:
            kwargs["aws_session_token"] = aws_session_token
    client = boto3.client("redshift-data", **kwargs)
    ids: list[str] = []
    for sql in sqls:
        params: dict[str, Any] = {"Database": database, "Sql": sql}
        if workgroup:
            params["WorkgroupName"] = workgroup
        elif cluster_identifier:
            params["ClusterIdentifier"] = cluster_identifier
        else:
            raise ValueError("Provide workgroup (serverless) or cluster_identifier")
        response = client.execute_statement(**params)
        ids.append(response["Id"])
        logger.info("Submitted Redshift statement %s", response["Id"])
    return ids
