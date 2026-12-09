from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from pipelines.extract_pipeline import run_extract
from pipelines.s3_pipeline import run_s3_upload
from utils.config import AwsSettings, PathSettings, RedditSettings, RedshiftSettings, Settings


def _settings(tmp_path) -> Settings:
    return Settings(
        reddit=RedditSettings(
            client_id="id",
            client_secret="secret",
            user_agent="ua",
            username="",
            password="",
            subreddit="dataengineering",
            post_limit=2,
            listing="hot",
        ),
        aws=AwsSettings(
            region="us-east-1",
            access_key_id="testing",
            secret_access_key="testing",
            session_token="",
            s3_bucket="pipeline-bucket",
            s3_raw_prefix="raw/",
            s3_transformed_prefix="transformed/",
            athena_database="reddit_catalog",
            athena_output="s3://pipeline-bucket/athena-results/",
            glue_job_name="reddit-ess-transform",
            glue_crawler_name="reddit-transformed-crawler",
            glue_database="reddit_catalog",
        ),
        redshift=RedshiftSettings(
            workgroup="wg",
            database="analytics",
            host="",
            port=5439,
            user="",
            password="",
            iam_role_arn="arn:aws:iam::123:role/copy",
            table="reddit_posts",
        ),
        paths=PathSettings(input_dir=tmp_path, output_dir=tmp_path),
    )


def test_run_extract_writes_csv(tmp_path, monkeypatch, fake_submissions) -> None:
    client = MagicMock()
    client.subreddit.return_value.hot.return_value = fake_submissions
    monkeypatch.setattr("pipelines.extract_pipeline.build_reddit_client", lambda **_: client)
    path = run_extract("reddit_test.csv", settings=_settings(tmp_path))
    assert path.endswith("reddit_test.csv")
    assert (tmp_path / "reddit_test.csv").is_file()


def test_run_s3_upload_uses_s3fs(tmp_path, monkeypatch) -> None:
    local = tmp_path / "reddit_test.csv"
    local.write_text("id\n1\n", encoding="utf-8")
    monkeypatch.setattr("pipelines.s3_pipeline.build_s3_client", lambda **_: MagicMock())
    monkeypatch.setattr("pipelines.s3_pipeline.ensure_bucket", lambda *_: None)
    fs = MagicMock()
    monkeypatch.setattr("pipelines.s3_pipeline.build_s3fs", lambda **_: fs)
    uri = run_s3_upload(str(local), settings=_settings(tmp_path))
    assert uri == "s3://pipeline-bucket/raw/reddit_test.csv"
    fs.put.assert_called_once()


def test_settings_namespace_roundtrip() -> None:
    ns = SimpleNamespace(s3_bucket="b")
    assert ns.s3_bucket == "b"
