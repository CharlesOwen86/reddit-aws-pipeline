"""Pandas equivalent of the Glue PySpark job (for local runs and unit tests).

The AWS Glue job in glue/reddit_transform.py applies the same contract:
concatenate edited, spoiler, and stickied into ess_updated, then drop those columns.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from utils.constants import (
    ESS_OUTPUT_COLUMN,
    ESS_SEPARATOR,
    ESS_SOURCE_COLUMNS,
    POST_FIELDS,
    TRANSFORMED_FIELDS,
)

logger = logging.getLogger(__name__)


def add_ess_updated(frame: pd.DataFrame, *, separator: str = ESS_SEPARATOR) -> pd.DataFrame:
    missing = [column for column in ESS_SOURCE_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"Input is missing required columns: {missing}")
    out = frame.copy()
    parts = [out[column].map(_flag_to_text) for column in ESS_SOURCE_COLUMNS]
    combined = parts[0]
    for part in parts[1:]:
        combined = combined + separator + part
    out[ESS_OUTPUT_COLUMN] = combined
    return out.drop(columns=list(ESS_SOURCE_COLUMNS))


def _flag_to_text(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "false"
    if isinstance(value, bool):
        return "true" if value else "false"
    text = str(value).strip()
    lowered = text.lower()
    if lowered in {"true", "false"}:
        return lowered
    if lowered in {"1", "yes"}:
        return "true"
    if lowered in {"0", "no", "", "nan", "none"}:
        return "false"
    return text


def transform_csv(source: str | Path, destination: str | Path) -> Path:
    src = Path(source)
    dest = Path(destination)
    dest.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.read_csv(src)
    extra = [column for column in frame.columns if column not in POST_FIELDS]
    ordered = [column for column in POST_FIELDS if column in frame.columns]
    working = frame[ordered + extra]
    transformed = add_ess_updated(working)
    keep = [column for column in TRANSFORMED_FIELDS if column in transformed.columns]
    transformed[keep].to_csv(dest, index=False)
    logger.info("Transformed %s -> %s (%s rows)", src, dest, len(transformed))
    return dest
