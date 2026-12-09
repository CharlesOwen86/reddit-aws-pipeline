from __future__ import annotations

import pandas as pd
import pytest

from etls.glue_transform import add_ess_updated, transform_csv
from glue import reddit_transform as glue_job
from utils.constants import ESS_OUTPUT_COLUMN, ESS_SEPARATOR, ESS_SOURCE_COLUMNS, TRANSFORMED_FIELDS


def test_add_ess_updated_concat_and_drop(sample_frame: pd.DataFrame) -> None:
    result = add_ess_updated(sample_frame)
    assert ESS_OUTPUT_COLUMN in result.columns
    for column in ESS_SOURCE_COLUMNS:
        assert column not in result.columns
    by_id = result.set_index("id")
    assert by_id.loc["abc123", ESS_OUTPUT_COLUMN] == "false,false,false"
    assert by_id.loc["def456", ESS_OUTPUT_COLUMN] == "true,true,false"
    assert by_id.loc["ghi789", ESS_OUTPUT_COLUMN] == "false,false,true"
    assert "1700000000.0" in str(by_id.loc["jkl012", ESS_OUTPUT_COLUMN])


def test_transform_csv_writes_contract(tmp_path, sample_posts_csv) -> None:
    dest = tmp_path / "transformed.csv"
    transform_csv(sample_posts_csv, dest)
    out = pd.read_csv(dest)
    assert list(out.columns) == list(TRANSFORMED_FIELDS)
    assert len(out) == 4


def test_missing_columns_raise() -> None:
    with pytest.raises(ValueError, match="missing required columns"):
        add_ess_updated(pd.DataFrame({"id": ["x"]}))


def test_glue_job_contract_matches_pandas() -> None:
    assert glue_job.ESS_SOURCE_COLUMNS == ESS_SOURCE_COLUMNS
    assert glue_job.ESS_OUTPUT_COLUMN == ESS_OUTPUT_COLUMN
    assert glue_job.ESS_SEPARATOR == ESS_SEPARATOR
