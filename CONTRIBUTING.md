# Contributing

Thanks for improving this pipeline. Keep changes small, tested, and free of secrets.

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
make install
```

Copy examples, never commit the filled-in files:

```bash
cp .env.example .env
cp config/config.ini.example config/config.ini
```

## Checks to run locally

```bash
make lint
make test
```

GitHub Actions runs the same Ruff + Pytest job on Python 3.11.

## Project conventions

- Put extract/load logic in `etls/`, orchestration callables in `pipelines/`, Airflow graphs in `dags/`.
- The Glue contract is fixed: concatenate `edited`, `spoiler`, and `stickied` into `ess_updated`, then drop those three columns. Keep `etls/glue_transform.py` and `glue/reddit_transform.py` aligned.
- Add unit tests with mocks or the CSV/JSON fixtures in `tests/fixtures/`. Tests must pass without Reddit or AWS credentials.
- Pin new Python dependencies in `requirements.txt` (runtime) or `requirements-dev.txt` (CI only).
- Do not commit `.env`, `config/config.ini`, `terraform.tfvars`, keys, tokens, or live data dumps.

## Pull requests

1. Branch from `main`.
2. Include tests for behavior changes.
3. Describe which pipeline path you touched: local Celery Airflow, MWAA, or S3 → Lambda → Glue.
