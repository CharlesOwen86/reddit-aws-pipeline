-- Query Glue-crawled Reddit data in Athena.
-- Set the workgroup output to s3://<bucket>/athena-results/ before running.

-- Raw landing table (CSV) after the raw crawler, if you add one.
-- SELECT * FROM reddit_catalog.raw LIMIT 20;

-- Transformed Parquet produced by the Glue job (edited/spoiler/stickied folded into ess_updated).
SELECT
    id,
    title,
    score,
    num_comments,
    author,
    from_unixtime(created_utc) AS created_at,
    url,
    over_18,
    ess_updated
FROM reddit_catalog.reddit_transformed
ORDER BY score DESC
LIMIT 50;

SELECT ess_updated, COUNT(*) AS posts
FROM reddit_catalog.reddit_transformed
GROUP BY ess_updated
ORDER BY posts DESC;
