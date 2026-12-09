"""Extract Reddit posts to a dated CSV under data/output."""

from __future__ import annotations

import argparse
import logging
from datetime import UTC, datetime
from pathlib import Path

from etls.reddit_extract import (
    build_reddit_client,
    default_output_name,
    fetch_subreddit_posts,
    write_posts_csv,
)
from utils.config import Settings, load_settings

logger = logging.getLogger(__name__)


def run_extract(
    file_name: str | None = None,
    *,
    settings: Settings | None = None,
    output_dir: str | Path | None = None,
) -> str:
    cfg = settings or load_settings()
    reddit = cfg.reddit
    client = build_reddit_client(
        client_id=reddit.client_id,
        client_secret=reddit.client_secret,
        user_agent=reddit.user_agent,
        username=reddit.username,
        password=reddit.password,
    )
    rows = fetch_subreddit_posts(
        client,
        reddit.subreddit,
        limit=reddit.post_limit,
        listing=reddit.listing,
    )
    name = file_name or default_output_name(reddit.subreddit, datetime.now(UTC))
    directory = Path(output_dir) if output_dir else cfg.paths.output_dir
    path = write_posts_csv(rows, directory / name)
    return str(path)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Extract subreddit posts to CSV")
    parser.add_argument("--file-name", default=None, help="Output CSV file name")
    parser.add_argument("--output-dir", default=None)
    args = parser.parse_args()
    path = run_extract(args.file_name, output_dir=args.output_dir)
    print(path)


if __name__ == "__main__":
    main()
