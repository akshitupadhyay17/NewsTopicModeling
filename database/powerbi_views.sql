----================================================
---- topic summary overview
----================================================
CREATE OR REPLACE VIEW vw_topic_summary AS
SELECT 
    t.topic_id,
    t.topic_label,
    COUNT(tr.result_id) AS total_articles,
    AVG(tr.confidence) AS avg_confidence,
    COUNT(DISTINCT ra.source_name) AS unique_sources,
    MAX(tr.classification_timestamp) AS last_updated,
    -- Time-based metrics
    SUM(CASE WHEN tr.classification_timestamp >= DATE_SUB(NOW(), INTERVAL 1 HOUR) THEN 1 ELSE 0 END) AS articles_last_hour,
    SUM(CASE WHEN tr.classification_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR) THEN 1 ELSE 0 END) AS articles_last_24h,
    SUM(CASE WHEN tr.confidence >= 0.7 THEN 1 ELSE 0 END) AS high_confidence_articles,
    SUM(CASE WHEN tr.confidence < 0.7 THEN 1 ELSE 0 END) AS low_confidence_articles
FROM topics t
LEFT JOIN topic_results tr ON t.topic_id = tr.topic_id
LEFT JOIN raw_articles ra ON tr.article_id = ra.article_id
GROUP BY t.topic_id, t.topic_label;

----================================================
---- KPI metrics (remove processing_status, use batch aggregates instead)
----================================================
CREATE OR REPLACE VIEW vw_kpi_metrics AS
SELECT 
    COUNT(DISTINCT ra.article_id) AS total_articles,
    COUNT(DISTINCT t.topic_id) AS active_topics,
    COUNT(DISTINCT ra.source_name) AS unique_sources,
    AVG(tr.confidence) AS overall_avg_confidence,
    MAX(ra.pubDate) AS latest_article_time,
    MAX(tr.classification_timestamp) AS latest_classification_time
FROM raw_articles ra
LEFT JOIN topic_results tr ON ra.article_id = tr.article_id
LEFT JOIN topics t ON tr.topic_id = t.topic_id
WHERE ra.pubDate >= DATE_SUB(NOW(), INTERVAL 30 DAY);

----================================================
---- Hourly trends 
----================================================
CREATE OR REPLACE VIEW vw_hourly_trends AS
SELECT 
    DATE_FORMAT(tr.classification_timestamp, '%Y-%m-%d %H:00:00') AS hour_bucket,
    t.topic_id,
    t.topic_label,
    COUNT(tr.result_id) AS article_count,
    AVG(tr.confidence) AS avg_confidence,
    COUNT(DISTINCT ra.source_name) AS unique_sources
FROM topic_results tr
INNER JOIN topics t ON tr.topic_id = t.topic_id
INNER JOIN raw_articles ra ON tr.article_id = ra.article_id
WHERE tr.classification_timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
GROUP BY 
    hour_bucket,
    t.topic_id, 
    t.topic_label
ORDER BY hour_bucket DESC;
----================================================
-- latest articles
----================================================
CREATE OR REPLACE VIEW vw_realtime_articles AS
SELECT 
    ra.article_id,
    ra.title,
    ra.source_name,
    ra.pubDate,
    t.topic_label,
    tr.confidence,
    tr.classification_timestamp,
    CASE 
        WHEN ra.pubDate >= DATE_SUB(NOW(), INTERVAL 1 HOUR) THEN 'Very Fresh'
        WHEN ra.pubDate >= DATE_SUB(NOW(), INTERVAL 6 HOUR) THEN 'Fresh'
        ELSE 'Recent'
    END AS freshness
FROM raw_articles ra
INNER JOIN topic_results tr ON ra.article_id = tr.article_id
INNER JOIN topics t ON tr.topic_id = t.topic_id
WHERE ra.pubDate >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
ORDER BY ra.pubDate DESC
LIMIT 100;
----================================================
---- Source performance
----================================================
CREATE OR REPLACE VIEW vw_source_analysis AS
SELECT 
    ra.source_name,
    COUNT(DISTINCT ra.article_id) AS total_articles,
    AVG(tr.confidence) AS avg_confidence,
    COUNT(DISTINCT t.topic_id) AS topic_diversity,
    SUM(CASE WHEN ra.pubDate >= DATE_SUB(NOW(), INTERVAL 24 HOUR) THEN 1 ELSE 0 END) AS articles_last_24h,
    MAX(ra.pubDate) AS latest_article
FROM raw_articles ra
INNER JOIN topic_results tr ON ra.article_id = tr.article_id
INNER JOIN topics t ON tr.topic_id = t.topic_id
WHERE ra.pubDate >= DATE_SUB(NOW(), INTERVAL 30 DAY)
GROUP BY ra.source_name
ORDER BY total_articles DESC;
----================================================
--- Bacth metrics
----================================================
CREATE OR REPLACE VIEW vw_batch_metrics AS
SELECT
    b.batch_id,
    b.batch_start,
    b.batch_end,
    b.raw_article_count,
    b.unique_article_count,
    b.deduplication_percent,
    b.preprocessing_duration_sec,
    b.lda_duration_sec,
    COUNT(tr.result_id) AS total_classifications,
    AVG(tr.confidence) AS avg_batch_confidence
FROM batch_metrics b
LEFT JOIN topic_results tr ON b.batch_id = tr.batch_id
GROUP BY
    b.batch_id, b.batch_start, b.batch_end, b.raw_article_count, b.unique_article_count, 
    b.deduplication_percent, b.preprocessing_duration_sec, b.lda_duration_sec;
