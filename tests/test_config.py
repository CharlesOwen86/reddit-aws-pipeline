from __future__ import annotations

from pathlib import Path

import pytest

from utils.config import load_settings


def test_load_settings_from_example_ini(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = Path("config/config.ini.example").read_text(encoding="utf-8")
    ini = tmp_path / "config.ini"
    ini.write_text(source, encoding="utf-8")
    for key in (
        "REDDIT_CLIENT_ID",
        "REDDIT_SUBREDDIT",
        "S3_BUCKET",
        "AWS_REGION",
        "REDDIT_POST_LIMIT",
    ):
        monkeypatch.delenv(key, raising=False)
    settings = load_settings(ini)
    assert settings.reddit.subreddit == "dataengineering"
    assert settings.reddit.post_limit == 50
    assert settings.aws.s3_raw_prefix.endswith("/")
    assert settings.redshift.table == "reddit_posts"


def test_env_overrides_ini(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ini = tmp_path / "config.ini"
    ini.write_text("[reddit]\nsubreddit = programming\npost_limit = 10\n", encoding="utf-8")
    monkeypatch.setenv("REDDIT_SUBREDDIT", "dataengineering")
    monkeypatch.setenv("REDDIT_POST_LIMIT", "7")
    monkeypatch.setenv("S3_BUCKET", "env-bucket")
    settings = load_settings(ini)
    assert settings.reddit.subreddit == "dataengineering"
    assert settings.reddit.post_limit == 7
    assert settings.aws.s3_bucket == "env-bucket"
