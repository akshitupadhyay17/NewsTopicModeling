-- ========================================
-- 0. Create and Use Database
-- ========================================
CREATE DATABASE IF NOT EXISTS TopicModelingDB;
USE TopicModelingDB;

-- ========================================
-- 1. Batch Metrics Table (FIXED)
-- Tracks ETL batch statistics and timing
-- ========================================
CREATE TABLE IF NOT EXISTS batch_metrics (
    batch_id VARCHAR(64) PRIMARY KEY,
    batch_start TIMESTAMP NOT NULL,
    batch_end TIMESTAMP NULL,
    raw_article_count INT NOT NULL DEFAULT 0,
    unique_article_count INT NOT NULL DEFAULT 0,
    deduplication_percent FLOAT NOT NULL DEFAULT 0.0,
    preprocessing_duration_sec FLOAT DEFAULT NULL,
    lda_duration_sec FLOAT DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ========================================
-- 2. Raw Articles Table
-- Stores ingested article data
-- ========================================
CREATE TABLE IF NOT EXISTS raw_articles (
    article_id VARCHAR(64) PRIMARY KEY,
    batch_id VARCHAR(64),
    title TEXT,
    url TEXT,
    creator TEXT,
    keywords TEXT,
    description TEXT,
    content LONGTEXT,
    pubDate VARCHAR(255),
    pubDateTZ VARCHAR(50),
    published_at TIMESTAMP NULL,
    source_id VARCHAR(100),
    source_name VARCHAR(255),
    language VARCHAR(50),
    country TEXT,
    category TEXT,
    sentiment_positive FLOAT,
    sentiment_neutral FLOAT,
    sentiment_negative FLOAT,
    ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    article_hash VARCHAR(255),
    
    INDEX idx_batch_id (batch_id),
    INDEX idx_ingestion_ts (ingestion_timestamp DESC),
    INDEX idx_article_hash (article_hash),
    INDEX idx_published_at (published_at DESC)
);

-- ========================================
-- 3. Preprocessed Articles Table
-- Cleaned and tokenized article content
-- ========================================
CREATE TABLE IF NOT EXISTS preprocessed_articles (
    preprocessed_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    article_id VARCHAR(64) NOT NULL,
    cleaned_text LONGTEXT NOT NULL,
    tokens LONGTEXT,
    lemmatized_text LONGTEXT,
    word_count INT DEFAULT 0,
    preprocessing_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    preprocessing_duration_sec FLOAT DEFAULT NULL,

    FOREIGN KEY (article_id) REFERENCES raw_articles(article_id)
        ON DELETE CASCADE ON UPDATE CASCADE,

    UNIQUE KEY uq_article_id (article_id),
    INDEX idx_preprocessing_ts (preprocessing_timestamp DESC),
    INDEX idx_word_count (word_count DESC)
);

-- ========================================
-- 4. Topics Master Table (ENHANCED)
-- LDA-inferred topic metadata
-- ========================================
CREATE TABLE IF NOT EXISTS topics (
    topic_id INT PRIMARY KEY,
    topic_name VARCHAR(100),
    topic_label VARCHAR(100) NOT NULL,
    keywords TEXT,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ========================================
-- 5. Topic Classification Results (ENHANCED)
-- Stores LDA classification per article
-- ========================================
CREATE TABLE IF NOT EXISTS topic_results (
    result_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    article_id VARCHAR(64) NOT NULL,
    preprocessed_id BIGINT NOT NULL,
    topic_id INT NOT NULL,
    confidence DECIMAL(6,5) NOT NULL,
    topic_distribution LONGTEXT,
    topic_keywords TEXT,
    model_version VARCHAR(20) DEFAULT '1.0',
    batch_id VARCHAR(64) NOT NULL,
    classification_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processing_duration_sec FLOAT DEFAULT NULL,

    FOREIGN KEY (article_id) REFERENCES raw_articles(article_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (preprocessed_id) REFERENCES preprocessed_articles(preprocessed_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(topic_id),

    UNIQUE KEY uq_preprocessed_id (preprocessed_id),
    INDEX idx_classification (classification_timestamp DESC, topic_id, confidence DESC),
    INDEX idx_batch_topic (batch_id, topic_id),
    INDEX idx_confidence (confidence DESC)
);

-- ========================================
-- 6. Insert Sample Topics for Testing (ENHANCED)
-- ========================================
INSERT IGNORE INTO topics (topic_id, topic_label, topic_name, keywords, description) VALUES
(0, 'Politics', 'Politics & Government', 'politics,government,election,policy,law,congress,senate,vote,campaign,democracy', 'Political news and government affairs'),
(1, 'Technology', 'Technology & Innovation', 'technology,software,AI,programming,computer,digital,innovation,tech,startup,data', 'Technology and software development news'),
(2, 'Business', 'Business & Economy', 'business,finance,economy,market,company,investment,trade,stock,money,corporate', 'Business and financial news'),
(3, 'Health', 'Health & Medicine', 'health,medical,doctor,treatment,disease,hospital,medicine,patient,healthcare,virus', 'Health and medical information'),
(4, 'Sports', 'Sports & Entertainment', 'sports,game,team,player,championship,football,basketball,soccer,entertainment,movie', 'Sports and entertainment news'),
(5, 'Environment', 'Environment & Climate', 'environment,climate,nature,green,sustainability,energy,carbon,pollution,weather,earth', 'Environmental and climate news'),
(6, 'Education', 'Education & Society', 'education,school,student,university,learning,teacher,college,research,study,academic', 'Educational news and information'),
(7, 'International', 'International Affairs', 'international,world,global,country,foreign,war,peace,diplomacy,trade,relations', 'International news and world affairs'),
(8, 'Science', 'Science & Research', 'science,research,discovery,experiment,study,scientist,laboratory,innovation,breakthrough,analysis', 'Scientific research and discoveries'),
(9, 'General', 'General News', 'news,update,information,report,article,breaking,latest,story,event,announcement', 'General news and miscellaneous topics');

-- ========================================
-- 7. Enhanced Views for BI Dashboard
-- ========================================
CREATE OR REPLACE VIEW vw_batch_topic_summary AS
SELECT
    b.batch_id,
    b.batch_start,
    b.batch_end,
    b.raw_article_count,
    b.unique_article_count,
    b.deduplication_percent,
    b.preprocessing_duration_sec,
    b.lda_duration_sec,
    t.topic_id,
    t.topic_label,
    t.topic_name,
    t.keywords as topic_keywords,
    tr.confidence,
    tr.classification_timestamp,
    tr.model_version
FROM batch_metrics b
LEFT JOIN topic_results tr ON b.batch_id = tr.batch_id
LEFT JOIN topics t ON tr.topic_id = t.topic_id;

-- ========================================
-- 8. Pipeline Health Check View
-- ========================================
CREATE OR REPLACE VIEW vw_pipeline_health AS
SELECT 
    'raw_articles' as table_name,
    COUNT(*) as total_records,
    MAX(ingestion_timestamp) as latest_timestamp,
    COUNT(DISTINCT batch_id) as unique_batches
FROM raw_articles
UNION ALL
SELECT 
    'preprocessed_articles' as table_name,
    COUNT(*) as total_records,
    MAX(preprocessing_timestamp) as latest_timestamp,
    AVG(word_count) as avg_word_count
FROM preprocessed_articles
UNION ALL
SELECT 
    'topic_results' as table_name,
    COUNT(*) as total_records,
    MAX(classification_timestamp) as latest_timestamp,
    AVG(confidence) as avg_confidence
FROM topic_results
UNION ALL
SELECT 
    'topics' as table_name,
    COUNT(*) as total_records,
    MAX(created_at) as latest_timestamp,
    NULL as metric
FROM topics;

-- ========================================
-- 9. Topic Analysis Views
-- ========================================
CREATE OR REPLACE VIEW vw_topic_summary AS
SELECT 
    t.topic_id,
    t.topic_name,
    t.topic_label,
    t.keywords,
    COUNT(tr.topic_id) as article_count,
    AVG(tr.confidence) as avg_confidence,
    MAX(tr.classification_timestamp) as latest_classification
FROM topics t
LEFT JOIN topic_results tr ON t.topic_id = tr.topic_id
GROUP BY t.topic_id, t.topic_name, t.topic_label, t.keywords
ORDER BY article_count DESC;

CREATE OR REPLACE VIEW vw_recent_classifications AS
SELECT 
    tr.topic_id,
    tr.confidence,
    tr.topic_keywords,
    t.topic_name,
    t.topic_label,
    ra.title,
    ra.published_at,
    ra.source_name,
    tr.classification_timestamp
FROM topic_results tr
JOIN topics t ON tr.topic_id = t.topic_id
JOIN raw_articles ra ON tr.article_id = ra.article_id
ORDER BY tr.classification_timestamp DESC;

-- ========================================
-- 10. Performance Metrics Views
-- ========================================
CREATE OR REPLACE VIEW vw_performance_metrics AS
SELECT 
    batch_id,
    batch_start,
    batch_end,
    raw_article_count,
    unique_article_count,
    preprocessing_duration_sec,
    lda_duration_sec,
    TIMESTAMPDIFF(SECOND, batch_start, batch_end) as total_duration_sec,
    CASE 
        WHEN batch_end IS NOT NULL THEN 'completed'
        ELSE 'failed'
    END as status
FROM batch_metrics
WHERE batch_start >= DATE_SUB(NOW(), INTERVAL 30 DAY)
ORDER BY batch_start DESC;

-- ========================================
-- 11. Data Quality Checks
-- ========================================
-- Check for articles without preprocessing
CREATE OR REPLACE VIEW vw_data_quality AS
SELECT 
    'articles_without_preprocessing' as check_name,
    COUNT(*) as count
FROM raw_articles ra
LEFT JOIN preprocessed_articles pa ON ra.article_id = pa.article_id
WHERE pa.article_id IS NULL
UNION ALL
SELECT 
    'preprocessed_without_topics' as check_name,
    COUNT(*) as count
FROM preprocessed_articles pa
LEFT JOIN topic_results tr ON pa.preprocessed_id = tr.preprocessed_id
WHERE tr.preprocessed_id IS NULL AND pa.word_count >= 50
UNION ALL
SELECT 
    'low_confidence_classifications' as check_name,
    COUNT(*) as count
FROM topic_results
WHERE confidence < 0.3;

-- ========================================
-- 12. Utilities and Status Verification
-- ========================================
-- Show table status
SELECT 
    TABLE_NAME,
    TABLE_ROWS,
    DATA_LENGTH,
    INDEX_LENGTH,
    CREATE_TIME,
    UPDATE_TIME
FROM INFORMATION_SCHEMA.TABLES 
WHERE TABLE_SCHEMA = 'TopicModelingDB'
ORDER BY TABLE_NAME;

-- Verify topics data
SELECT 
    topic_id,
    topic_label,
    topic_name,
    LEFT(keywords, 50) as sample_keywords
FROM topics 
ORDER BY topic_id;

-- Check data readiness
SELECT 
    'Total Articles' as metric,
    COUNT(*) as value
FROM raw_articles
UNION ALL
SELECT 
    'Preprocessed Articles',
    COUNT(*)
FROM preprocessed_articles
UNION ALL
SELECT 
    'Articles Ready for Modeling',
    COUNT(*)
FROM preprocessed_articles
WHERE word_count >= 50
UNION ALL
SELECT 
    'Classified Articles',
    COUNT(*)
FROM topic_results
UNION ALL
SELECT 
    'Available Topics',
    COUNT(*)
FROM topics;

-- Final status messages
SELECT ' Enhanced database schema created successfully' AS status;
SELECT ' Ready for topic modeling pipeline testing' AS pipeline_status;
SELECT ' All views and tables configured for dashboard' AS dashboard_status;
ALTER TABLE topic_results
ADD COLUMN keywords TEXT;
DELETE FROM topics WHERE topic_id = 9;
