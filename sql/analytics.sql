-- Warehouse analytics after COPY succeeds.

SELECT
    author,
    COUNT(*) AS posts,
    SUM(score) AS total_score,
    AVG(score)::BIGINT AS avg_score
FROM reddit_posts
GROUP BY author
ORDER BY total_score DESC
LIMIT 20;

SELECT
    DATE_TRUNC('day', TIMESTAMP 'epoch' + created_utc * INTERVAL '1 second') AS post_day,
    COUNT(*) AS posts,
    AVG(score) AS avg_score
FROM reddit_posts
GROUP BY 1
ORDER BY 1;

SELECT *
FROM reddit_posts
WHERE ess_updated LIKE '%true%'
ORDER BY score DESC
LIMIT 25;
