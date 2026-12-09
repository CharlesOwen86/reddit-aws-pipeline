"""Pull subreddit posts through PRAW and write a local CSV."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import praw
from praw.models import Submission

from utils.constants import POST_FIELDS

logger = logging.getLogger(__name__)


def build_reddit_client(
    *,
    client_id: str,
    client_secret: str,
    user_agent: str,
    username: str = "",
    password: str = "",
) -> praw.Reddit:
    if not client_id or not client_secret:
        raise ValueError("Reddit client_id and client_secret are required")
    kwargs: dict[str, str] = {
        "client_id": client_id,
        "client_secret": client_secret,
        "user_agent": user_agent or "reddit-aws-pipeline/1.0",
    }
    if username and password:
        kwargs["username"] = username
        kwargs["password"] = password
    return praw.Reddit(**kwargs)


def _stringify_author(author: Any) -> str:
    if author is None:
        return "[deleted]"
    return str(author)


def _stringify_edited(edited: Any) -> str:
    if edited is True:
        return "true"
    if edited is False or edited is None:
        return "false"
    return str(edited)


def submission_to_row(submission: Submission | Any) -> dict[str, Any]:
    """Map a PRAW submission (or a duck-typed object) onto the CSV contract."""
    return {
        "id": str(getattr(submission, "id", "")),
        "title": str(getattr(submission, "title", "") or ""),
        "score": int(getattr(submission, "score", 0) or 0),
        "num_comments": int(getattr(submission, "num_comments", 0) or 0),
        "author": _stringify_author(getattr(submission, "author", None)),
        "created_utc": float(getattr(submission, "created_utc", 0) or 0),
        "url": str(getattr(submission, "url", "") or ""),
        "over_18": bool(getattr(submission, "over_18", False)),
        "edited": _stringify_edited(getattr(submission, "edited", False)),
        "spoiler": bool(getattr(submission, "spoiler", False)),
        "stickied": bool(getattr(submission, "stickied", False)),
    }


def fetch_subreddit_posts(
    reddit: praw.Reddit,
    subreddit_name: str,
    *,
    limit: int = 50,
    listing: str = "hot",
) -> list[dict[str, Any]]:
    subreddit = reddit.subreddit(subreddit_name)
    listing_name = (listing or "hot").lower()
    listings = {
        "hot": subreddit.hot,
        "new": subreddit.new,
        "top": subreddit.top,
        "rising": subreddit.rising,
    }
    if listing_name not in listings:
        raise ValueError(f"Unsupported listing '{listing}'. Choose from {sorted(listings)}")
    rows: list[dict[str, Any]] = []
    for submission in listings[listing_name](limit=limit):
        rows.append(submission_to_row(submission))
    logger.info("Extracted %s posts from r/%s (%s)", len(rows), subreddit_name, listing_name)
    return rows


def rows_to_frame(rows: Iterable[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(list(rows), columns=list(POST_FIELDS))
    if frame.empty:
        return pd.DataFrame(columns=list(POST_FIELDS))
    return frame[list(POST_FIELDS)]


def write_posts_csv(rows: Iterable[dict[str, Any]], destination: str | Path) -> Path:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = rows_to_frame(rows)
    frame.to_csv(path, index=False)
    logger.info("Wrote %s rows to %s", len(frame), path)
    return path


def default_output_name(subreddit: str, run_at: datetime | None = None) -> str:
    stamp = (run_at or datetime.now(UTC)).strftime("%Y%m%d")
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in subreddit)
    return f"reddit_{safe}_{stamp}.csv"
