"""Column contracts shared by extract, Glue, Athena, and Redshift."""

from __future__ import annotations

POST_FIELDS: tuple[str, ...] = (
    "id",
    "title",
    "score",
    "num_comments",
    "author",
    "created_utc",
    "url",
    "over_18",
    "edited",
    "spoiler",
    "stickied",
)

# Glue concatenates these three flags into ess_updated, then drops the sources.
ESS_SOURCE_COLUMNS: tuple[str, ...] = ("edited", "spoiler", "stickied")
ESS_OUTPUT_COLUMN = "ess_updated"
ESS_SEPARATOR = ","

TRANSFORMED_FIELDS: tuple[str, ...] = tuple(
    field for field in POST_FIELDS if field not in ESS_SOURCE_COLUMNS
) + (ESS_OUTPUT_COLUMN,)

DEFAULT_SUBREDDIT = "dataengineering"
DEFAULT_LISTING = "hot"
DEFAULT_POST_LIMIT = 50
DEFAULT_OUTPUT_DIR = "data/output"
DEFAULT_INPUT_DIR = "data/input"

S3_RAW_PREFIX = "raw/"
S3_TRANSFORMED_PREFIX = "transformed/"
S3_SCRIPTS_PREFIX = "scripts/"
S3_ATHENA_PREFIX = "athena-results/"
