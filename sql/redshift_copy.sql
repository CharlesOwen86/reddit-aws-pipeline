-- Run against Redshift Serverless (Data API or query editor).
-- Replace the bucket and IAM role before executing.

CREATE TABLE IF NOT EXISTS reddit_posts (
    id            VARCHAR(32),
    title         VARCHAR(512),
    score         BIGINT,
    num_comments  BIGINT,
    author        VARCHAR(256),
    created_utc   DOUBLE PRECISION,
    url           VARCHAR(2048),
    over_18       BOOLEAN,
    ess_updated   VARCHAR(64)
);

COPY reddit_posts
FROM 's3://your-reddit-pipeline-bucket/transformed/'
IAM_ROLE 'arn:aws:iam::123456789012:role/reddit-pipeline-redshift'
FORMAT AS PARQUET;
