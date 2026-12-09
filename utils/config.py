"""Load pipeline settings from config.ini with environment-variable overrides."""

from __future__ import annotations

import os
from configparser import ConfigParser
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INI = PROJECT_ROOT / "config" / "config.ini"


def _strip(value: str | None) -> str:
    return (value or "").strip()


def _ini_get(parser: ConfigParser, section: str, key: str, fallback: str = "") -> str:
    if parser.has_option(section, key):
        return _strip(parser.get(section, key, fallback=fallback))
    return fallback


def _env_or_ini(env_name: str, parser: ConfigParser, section: str, key: str, fallback: str = "") -> str:
    env_value = os.environ.get(env_name)
    if env_value is not None and env_value != "":
        return env_value
    return _ini_get(parser, section, key, fallback)


@dataclass(frozen=True)
class RedditSettings:
    client_id: str
    client_secret: str
    user_agent: str
    username: str
    password: str
    subreddit: str
    post_limit: int
    listing: str


@dataclass(frozen=True)
class AwsSettings:
    region: str
    access_key_id: str
    secret_access_key: str
    session_token: str
    s3_bucket: str
    s3_raw_prefix: str
    s3_transformed_prefix: str
    athena_database: str
    athena_output: str
    glue_job_name: str
    glue_crawler_name: str
    glue_database: str


@dataclass(frozen=True)
class RedshiftSettings:
    workgroup: str
    database: str
    host: str
    port: int
    user: str
    password: str
    iam_role_arn: str
    table: str


@dataclass(frozen=True)
class PathSettings:
    input_dir: Path
    output_dir: Path


@dataclass(frozen=True)
class Settings:
    reddit: RedditSettings
    aws: AwsSettings
    redshift: RedshiftSettings
    paths: PathSettings

    @property
    def project_root(self) -> Path:
        return PROJECT_ROOT


def load_settings(ini_path: str | Path | None = None) -> Settings:
    parser = ConfigParser()
    path = Path(ini_path) if ini_path else DEFAULT_INI
    if path.exists():
        parser.read(path)

    reddit = RedditSettings(
        client_id=_env_or_ini("REDDIT_CLIENT_ID", parser, "reddit", "client_id"),
        client_secret=_env_or_ini("REDDIT_CLIENT_SECRET", parser, "reddit", "client_secret"),
        user_agent=_env_or_ini(
            "REDDIT_USER_AGENT",
            parser,
            "reddit",
            "user_agent",
            "reddit-aws-pipeline/1.0",
        ),
        username=_env_or_ini("REDDIT_USERNAME", parser, "reddit", "username"),
        password=_env_or_ini("REDDIT_PASSWORD", parser, "reddit", "password"),
        subreddit=_env_or_ini("REDDIT_SUBREDDIT", parser, "reddit", "subreddit", "dataengineering"),
        post_limit=int(_env_or_ini("REDDIT_POST_LIMIT", parser, "reddit", "post_limit", "50")),
        listing=_env_or_ini("REDDIT_LISTING", parser, "reddit", "listing", "hot"),
    )

    raw_prefix = _env_or_ini("S3_RAW_PREFIX", parser, "aws", "s3_raw_prefix", "raw/")
    transformed_prefix = _env_or_ini(
        "S3_TRANSFORMED_PREFIX", parser, "aws", "s3_transformed_prefix", "transformed/"
    )
    aws = AwsSettings(
        region=_env_or_ini("AWS_REGION", parser, "aws", "region", "us-east-1"),
        access_key_id=_env_or_ini("AWS_ACCESS_KEY_ID", parser, "aws", "access_key_id"),
        secret_access_key=_env_or_ini("AWS_SECRET_ACCESS_KEY", parser, "aws", "secret_access_key"),
        session_token=_env_or_ini("AWS_SESSION_TOKEN", parser, "aws", "session_token"),
        s3_bucket=_env_or_ini("S3_BUCKET", parser, "aws", "s3_bucket"),
        s3_raw_prefix=raw_prefix if raw_prefix.endswith("/") else f"{raw_prefix}/",
        s3_transformed_prefix=(
            transformed_prefix if transformed_prefix.endswith("/") else f"{transformed_prefix}/"
        ),
        athena_database=_env_or_ini("GLUE_DATABASE", parser, "aws", "athena_database", "reddit_catalog"),
        athena_output=_env_or_ini("ATHENA_OUTPUT_S3", parser, "aws", "athena_output"),
        glue_job_name=_env_or_ini("GLUE_JOB_NAME", parser, "aws", "glue_job_name", "reddit-ess-transform"),
        glue_crawler_name=_env_or_ini(
            "GLUE_CRAWLER_NAME", parser, "aws", "glue_crawler_name", "reddit-transformed-crawler"
        ),
        glue_database=_env_or_ini("GLUE_DATABASE", parser, "aws", "glue_database", "reddit_catalog"),
    )

    redshift = RedshiftSettings(
        workgroup=_env_or_ini("REDSHIFT_WORKGROUP", parser, "redshift", "workgroup", "reddit-pipeline-wg"),
        database=_env_or_ini("REDSHIFT_DATABASE", parser, "redshift", "database", "analytics"),
        host=_env_or_ini("REDSHIFT_HOST", parser, "redshift", "host"),
        port=int(_env_or_ini("REDSHIFT_PORT", parser, "redshift", "port", "5439")),
        user=_env_or_ini("REDSHIFT_USER", parser, "redshift", "user"),
        password=_env_or_ini("REDSHIFT_PASSWORD", parser, "redshift", "password"),
        iam_role_arn=_env_or_ini("REDSHIFT_IAM_ROLE_ARN", parser, "redshift", "iam_role_arn"),
        table=_env_or_ini("REDSHIFT_TABLE", parser, "redshift", "table", "reddit_posts"),
    )

    input_dir = _env_or_ini("INPUT_DIR", parser, "paths", "input_dir", "data/input")
    output_dir = _env_or_ini("OUTPUT_DIR", parser, "paths", "output_dir", "data/output")
    paths = PathSettings(
        input_dir=(PROJECT_ROOT / input_dir).resolve() if not Path(input_dir).is_absolute() else Path(input_dir),
        output_dir=(PROJECT_ROOT / output_dir).resolve() if not Path(output_dir).is_absolute() else Path(output_dir),
    )
    return Settings(reddit=reddit, aws=aws, redshift=redshift, paths=paths)


def aws_credential_kwargs(aws: AwsSettings) -> dict[str, str]:
    """Keyword args for boto3 / s3fs when keys are present; empty dict uses the default chain."""
    if not aws.access_key_id or not aws.secret_access_key:
        return {}
    kwargs = {
        "aws_access_key_id": aws.access_key_id,
        "aws_secret_access_key": aws.secret_access_key,
    }
    if aws.session_token:
        kwargs["aws_session_token"] = aws.session_token
    return kwargs
