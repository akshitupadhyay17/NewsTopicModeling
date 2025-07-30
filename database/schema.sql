-- ========================================
-- 0. Create and Use Database
-- ========================================
CREATE DATABASE IF NOT EXISTS TopicModelingDB;
USE TopicModelingDB;

-- ========================================
-- 1. Batch Metrics Table
-- Tracks ETL batch statistics and timing
-- ========================================
CREATE TABLE IF NOT EXISTS batch_metrics (
    batch_id VARCHAR(64) PRIMARY KEY,
    batch_start TIMESTAMP NOT NULL,
    batch_end TIMESTAMP NOT NULL,
    raw_article_count INT NOT NULL,
    unique_article_count INT NOT NULL,
    deduplication_percent FLOAT NOT NULL,
    preprocessing_duration_sec FLOAT DEFAULT NULL,
    lda_duration_sec FLOAT DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ========================================
-- 2. Raw Articles Table
-- Stores ingested article data
-- ========================================
CREATE TABLE raw_articles (
  article_id VARCHAR(50) PRIMARY KEY,
  batch_id VARCHAR(50),
  title TEXT,
  url TEXT,
  creator TEXT,
  keywords TEXT,
  description TEXT,
  content LONGTEXT,
  pubDate VARCHAR(255),
  pubDateTZ VARCHAR(50),
  source_id VARCHAR(100),
  source_name VARCHAR(255),
  language VARCHAR(50),
  country TEXT,
  category TEXT,
  sentiment_positive FLOAT,
  sentiment_neutral FLOAT,
  sentiment_negative FLOAT,
  ingestion_timestamp DATETIME,
  article_hash VARCHAR(255)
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
    word_count INT,

    preprocessing_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    preprocessing_duration_sec FLOAT,

    FOREIGN KEY (article_id) REFERENCES raw_articles(article_id)
        ON DELETE CASCADE ON UPDATE CASCADE,

    UNIQUE KEY uq_article_id (article_id),
    INDEX idx_preprocessing_ts (preprocessing_timestamp DESC)
);

-- ========================================
-- 4. Topics Master Table
-- LDA-inferred topic metadata
-- ========================================
CREATE TABLE IF NOT EXISTS topics (
    topic_id INT PRIMARY KEY,
    topic_label VARCHAR(100) NOT NULL,
    topic_keywords TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ========================================
-- 5. Topic Classification Results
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
    processing_duration_sec FLOAT,

    FOREIGN KEY (article_id) REFERENCES raw_articles(article_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (preprocessed_id) REFERENCES preprocessed_articles(preprocessed_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(topic_id),
    FOREIGN KEY (batch_id) REFERENCES batch_metrics(batch_id)
        ON DELETE CASCADE ON UPDATE CASCADE,

    UNIQUE KEY uq_preprocessed_id (preprocessed_id),
    INDEX idx_classification (classification_timestamp DESC, topic_id, confidence DESC),
    INDEX idx_batch_topic (batch_id, topic_id)
);

-- ========================================
-- 6. View for BI Dashboard
-- Combines batch & topic metrics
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
    tr.confidence,
    tr.topic_keywords,
    tr.classification_timestamp,
    tr.model_version
FROM batch_metrics b
JOIN topic_results tr ON b.batch_id = tr.batch_id
JOIN topics t ON tr.topic_id = t.topic_id;

-- ========================================
-- Utilities
-- ========================================
SHOW TABLES;
SELECT COUNT(*) AS total_topics FROM topics;
SELECT '✅ Database schema created successfully' AS status;




-- ========================================
-- 1. Batch Metrics Table
-- Tracks ETL batch statistics and timing
-- ========================================
CREATE TABLE IF NOT EXISTS batch_metrics (
    batch_id VARCHAR(64) PRIMARY KEY,
    batch_start TIMESTAMP NOT NULL,
    batch_end TIMESTAMP NULL,  -- Changed from NOT NULL to NULL
    raw_article_count INT NOT NULL,
    unique_article_count INT NOT NULL,
    deduplication_percent FLOAT NOT NULL,
    preprocessing_duration_sec FLOAT DEFAULT NULL,
    lda_duration_sec FLOAT DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ========================================
-- 4. Topics Table (Add sample data)
-- ========================================
CREATE TABLE IF NOT EXISTS topics (
    topic_id INT PRIMARY KEY,
    topic_label VARCHAR(100) NOT NULL,
    keywords TEXT,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert sample topics for testing
INSERT IGNORE INTO topics (topic_id, topic_label, keywords, description) VALUES
(0, 'Technology', 'technology,software,AI,programming,computer', 'Technology and software development'),
(1, 'Business', 'business,finance,economy,market,company', 'Business and financial news'),
(2, 'Science', 'science,research,study,discovery,medical', 'Scientific research and discoveries'),
(3, 'Sports', 'sports,game,team,player,championship', 'Sports and athletic events'),
(4, 'Politics', 'politics,government,election,policy,law', 'Political news and government'),
(5, 'Health', 'health,medical,doctor,treatment,disease', 'Health and medical information'),
(6, 'Entertainment', 'entertainment,movie,music,celebrity,show', 'Entertainment and media'),
(7, 'Education', 'education,school,student,university,learning', 'Educational news and information'),
(8, 'Environment', 'environment,climate,nature,green,sustainability', 'Environmental and climate news'),
(9, 'General', 'news,update,information,report,article', 'General news and miscellaneous topics');