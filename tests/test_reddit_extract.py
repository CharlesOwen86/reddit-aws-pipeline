from __future__ import annotations

from datetime import UTC
from types import SimpleNamespace
from unittest.mock import MagicMock

import pandas as pd
import pytest

from etls.reddit_extract import (
    build_reddit_client,
    default_output_name,
    fetch_subreddit_posts,
    rows_to_frame,
    submission_to_row,
    write_posts_csv,
)
from utils.constants import POST_FIELDS


def test_submission_to_row_deleted_author_and_edited_timestamp(fake_submissions) -> None:
    deleted = next(item for item in fake_submissions if item.id == "jkl012")
    row = submission_to_row(deleted)
    assert row["author"] == "[deleted]"
    assert row["edited"] == "1700000000.0"
    assert row["over_18"] is True
    assert set(row) == set(POST_FIELDS)


def test_submission_to_row_boolean_flags(fake_submissions) -> None:
    hot = next(item for item in fake_submissions if item.id == "def456")
    row = submission_to_row(hot)
    assert row["edited"] == "true"
    assert row["spoiler"] is True
    assert row["stickied"] is False


def test_fetch_subreddit_posts_uses_listing(fake_submissions) -> None:
    reddit = MagicMock()
    reddit.subreddit.return_value.hot.return_value = fake_submissions
    rows = fetch_subreddit_posts(reddit, "dataengineering", limit=10, listing="hot")
    reddit.subreddit.assert_called_once_with("dataengineering")
    reddit.subreddit.return_value.hot.assert_called_once_with(limit=10)
    assert len(rows) == 4
    assert rows[0]["id"] == "abc123"


def test_fetch_rejects_unknown_listing() -> None:
    with pytest.raises(ValueError, match="Unsupported listing"):
        fetch_subreddit_posts(MagicMock(), "dataengineering", listing="controversial")


def test_write_posts_csv_from_fixture(tmp_path, sample_posts_json) -> None:
    rows = [submission_to_row(SimpleNamespace(**row)) for row in sample_posts_json]
    path = write_posts_csv(rows, tmp_path / "out.csv")
    frame = pd.read_csv(path)
    assert list(frame.columns) == list(POST_FIELDS)
    assert len(frame) == 4


def test_rows_to_frame_empty() -> None:
    frame = rows_to_frame([])
    assert list(frame.columns) == list(POST_FIELDS)
    assert frame.empty


def test_build_reddit_client_requires_keys() -> None:
    with pytest.raises(ValueError, match="client_id"):
        build_reddit_client(client_id="", client_secret="", user_agent="ua")


def test_default_output_name() -> None:
    from datetime import datetime

    name = default_output_name("dataengineering", datetime(2024, 3, 1, tzinfo=UTC))
    assert name == "reddit_dataengineering_20240301.csv"
