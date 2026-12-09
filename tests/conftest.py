from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def project_root() -> Path:
    return ROOT


@pytest.fixture
def sample_posts_json() -> list[dict]:
    return json.loads((FIXTURES / "sample_posts.json").read_text(encoding="utf-8"))


@pytest.fixture
def sample_posts_csv() -> Path:
    return FIXTURES / "sample_posts.csv"


@pytest.fixture
def sample_frame(sample_posts_csv: Path) -> pd.DataFrame:
    return pd.read_csv(sample_posts_csv)


@pytest.fixture
def fake_submissions(sample_posts_json: list[dict]) -> list[SimpleNamespace]:
    posts = []
    for row in sample_posts_json:
        posts.append(SimpleNamespace(**row))
    return posts
