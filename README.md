# Reddit → AWS End-to-End Data Pipeline

Batch ETL that extracts subreddit posts with PRAW, lands a local CSV, uploads it to Amazon S3 with **s3fs**, transforms it in **AWS Glue** (PySpark), catalogs it for **Athena**, and **COPY**s Parquet into **Amazon Redshift Serverless**.

Orchestration runs on **Apache Airflow 2.x** with the **Celery executor**, **Redis**, and **Postgres** via Docker Compose. The same graph has an **Amazon MWAA** variant and an **event-driven** path (S3 → Lambda → Glue → Athena).

This repository recreates the architecture from CodeWithYu’s playlist [AWS End to End Data Engineering Projects](https://www.youtube.com/watch?v=LSlt6iVI_9Y&list=PL_Ct8Cox2p8WjETeFftZePYTvuTRDx5h-) (first video: [Reddit Data Pipeline Engineering](https://www.youtube.com/watch?v=LSlt6iVI_9Y)) in original code. It is not a copy of [airscholar/RedditDataEngineering](https://github.com/airscholar/RedditDataEngineering).

## Architecture

```mermaid
flowchart LR
  subgraph Extract
    Reddit[Reddit API / PRAW]
    CSV[Local CSV<br/>data/output]
    Reddit --> CSV
  end

  subgraph Orchestration
    Compose[Docker Compose<br/>Airflow 2 Celery + Redis + Postgres]
    MWAA[Amazon MWAA]
    Lambda[S3 ObjectCreated Lambda]
  end

  subgraph AWS
    S3Raw[S3 raw/]
    GlueJob[Glue PySpark<br/>ess_updated]
    S3Tx[S3 transformed/]
    Crawler[Glue Crawler]
    Catalog[Glue Data Catalog]
    Athena[Amazon Athena]
    RS[Redshift Serverless]
  end

  CSV --> Compose
  Compose --> S3Raw
  MWAA --> S3Raw
  S3Raw --> GlueJob
  S3Raw --> Lambda
  Lambda --> GlueJob
  GlueJob --> S3Tx
  S3Tx --> Crawler
  Crawler --> Catalog
  Catalog --> Athena
  S3Tx --> RS
```

**Glue contract:** concatenate `edited`, `spoiler`, and `stickied` into `ess_updated` (comma-separated), drop those three columns, write Snappy Parquet under `s3://<bucket>/transformed/`.

## Playlist coverage

| Source | What this repo implements |
| --- | --- |
| Video 1 — Reddit Data Pipeline Engineering (`LSlt6iVI_9Y`) | PRAW extract, Airflow Celery Compose, local CSV, s3fs upload, Glue PySpark `ess_updated`, crawler, Athena SQL, Redshift load |
| Later playlist / AWS-native stacks | `dags/mwaa_reddit_pipeline_dag.py` (MWAA + Amazon provider operators) and `lambda/s3_glue_trigger.py` (S3 → Lambda → Glue, then Athena on the crawled table) |

Smart City / Kafka streaming videos in the wider CodeWithYu catalog are a different domain and are not inlined here.

## Repository layout

```
config/          config.ini.example (no secrets)
dags/            Celery DAG + MWAA DAG
data/input       Sample CSV for offline runs
data/output      Extracted CSVs (gitignored)
etls/            PRAW, s3fs, Glue-equivalent pandas, Redshift COPY
pipelines/       Callable entry points used by DAGs and the CLI
glue/            PySpark Glue job
lambda/          Event-driven S3 trigger
sql/             Athena + Redshift examples
terraform/       S3, Glue, IAM, Athena, Lambda, optional Redshift/MWAA
tests/           Unit tests + fixtures (no Reddit keys required)
utils/           Settings and column contracts
logs/ plugins/   Airflow mounts
```

## Prerequisites

- Python 3.11
- Docker + Docker Compose
- A Reddit app (see below)
- An AWS account (S3, Glue, Athena, optional Redshift Serverless / MWAA)

## Local run

```bash
git clone <this-repo>
cd <this-repo>
python3.11 -m venv .venv
source .venv/bin/activate
make install
make lint
make test
```

Tests use `tests/fixtures/sample_posts.csv` and `tests/fixtures/sample_posts.json`. They do not call Reddit or AWS.

### Extract without Airflow (needs Reddit credentials)

```bash
cp config/config.ini.example config/config.ini
# edit config.ini or export REDDIT_* environment variables
python -m pipelines.extract_pipeline
```

### Offline transform (no Spark, no AWS)

```bash
make transform
# writes data/output/sample_transformed.csv with ess_updated
```

### Airflow (Celery executor)

```bash
cp .env.example .env
cp config/config.ini.example config/config.ini
# fill Reddit + AWS values in those files — they are gitignored
make up
```

Open [http://localhost:8080](http://localhost:8080) (default `admin` / `admin` from `.env.example`). Enable `reddit_to_redshift_pipeline`.

Tear down with `make down`.

Compose services: `postgres`, `redis`, `airflow-init`, `airflow-webserver`, `airflow-scheduler`, `airflow-worker`. The image is `apache/airflow:2.9.3-python3.11` plus `requirements-airflow.txt`.

## Reddit app

1. Sign in at [https://www.reddit.com/prefs/apps](https://www.reddit.com/prefs/apps).
2. Create an app → **script** (username/password) or **web/installed** for read-only client credentials.
3. Copy the client id (under the app name) and secret into `config/config.ini` or `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET`.
4. Set `user_agent` to a unique string that includes your username, e.g. `reddit-aws-pipeline/1.0 by myuser`.
5. For a script app, also set `username` and `password`.
6. Default subreddit is `dataengineering`; override with `REDDIT_SUBREDDIT`.

Never commit `config/config.ini` or `.env`.

## AWS setup

### IAM (minimum)

Create a user or role the Airflow worker can assume, or put keys only in local `.env`:

| Service | Actions |
| --- | --- |
| S3 | `ListBucket`, `GetObject`, `PutObject` on the data bucket |
| Glue | `StartJobRun`, `GetJobRun`, `StartCrawler`, `GetCrawler` |
| Athena | `StartQueryExecution`, `GetQueryResults` (workgroup output on S3) |
| Redshift Data API | `ExecuteStatement`, `DescribeStatement` plus `redshift-serverless:GetCredentials` |
| Redshift COPY | Separate role `redshift.amazonaws.com` can assume, with `s3:GetObject` on `transformed/` |

Terraform creates these roles. Attach the Redshift COPY role ARN as `REDSHIFT_IAM_ROLE_ARN`.

### Terraform

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
# set aws_region, optional bucket_name, VPC/subnets if enabling Redshift or MWAA
terraform init
terraform plan
terraform apply
```

**Always created:** S3 lake (`raw/`, `transformed/`, `scripts/`, `athena-results/`), Glue database + PySpark job + crawler, IAM for Glue/Redshift COPY, Athena workgroup.

**Parameterized:**

- `enable_event_driven` (default `true`) — Lambda + S3 notification on `raw/`
- `enable_redshift` (default `false`) — Redshift Serverless namespace/workgroup (needs `vpc_id`, `subnet_ids`, admin password)
- `enable_mwaa` (default `false`) — MWAA environment (needs two private subnets)

Copy outputs into `.env` / `config.ini` (`S3_BUCKET`, `GLUE_JOB_NAME`, `ATHENA_OUTPUT_S3`, `REDSHIFT_IAM_ROLE_ARN`, …).

Upload DAGs to `s3://<bucket>/mwaa/dags` if you turn MWAA on, and `requirements-airflow.txt` to `s3://<bucket>/mwaa/requirements.txt`.

### Athena

Use workgroup output `s3://<bucket>/athena-results/` and the queries in `sql/athena_explore.sql`.

### Redshift

`sql/redshift_copy.sql` creates `reddit_posts` and COPY from Parquet. Analytics examples: `sql/analytics.sql`.

## Configuration

| File | Purpose |
| --- | --- |
| `config/config.ini.example` | Reddit, AWS, Redshift, local paths |
| `.env.example` | Compose + the same keys as environment overrides |

Environment variables win over INI keys (`utils/config.py`).

## License

MIT — see [LICENSE](LICENSE).
