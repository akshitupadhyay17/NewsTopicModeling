-- =====================================================
-- Essential MySQL Schema for Real-Time Topic Modeling Pipeline
-- Optimized for Streamlit/BI, Deduplication, Batching, and Analytics
-- =====================================================

CREATE DATABASE IF NOT EXISTS TopicModelingDB;
USE TopicModelingDB;

-- =====================================================
-- 1. Batch Processing Master Table
-- Tracks each 20-minute batch: deduplication, durations, all backend metrics
-- =====================================================
CREATE TABLE IF NOT EXISTS batch_metrics (
    batch_id VARCHAR(64) PRIMARY KEY,
    batch_start TIMESTAMP NOT NULL,
    batch_end TIMESTAMP NOT NULL,
    raw_article_count INT NOT NULL,
    unique_article_count INT NOT NULL,
    deduplication_percent FLOAT NOT NULL,
    preprocessing_duration_sec FLOAT,
    lda_duration_sec FLOAT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =====================================================
-- 2. Raw Articles
-- Unique article_id (hash/URL) + batch reference, ready for fast dedup & metrics
-- =====================================================
CREATE TABLE IF NOT EXISTS raw_articles (
    article_id VARCHAR(64) PRIMARY KEY,
    batch_id VARCHAR(64) NOT NULL,
    article_hash VARCHAR(128),
    title TEXT,
    link TEXT,
    creator TEXT,
    keywords TEXT,
    description TEXT,
    content LONGTEXT,
    pubDate DATETIME,
    pubDateTZ VARCHAR(16),
    source_id VARCHAR(128),
    source_name VARCHAR(128),
    language VARCHAR(32),
    country TEXT,
    category TEXT,
    sentiment_positive FLOAT,
    sentiment_neutral FLOAT,
    sentiment_negative FLOAT,
    ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (batch_id) REFERENCES batch_metrics(batch_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    INDEX idx_batch_id (batch_id)
);

-- =====================================================
-- 3. Preprocessed Articles Table
-- Each article_id preprocesses exactly once per batch; robust for ML steps
-- =====================================================
CREATE TABLE IF NOT EXISTS preprocessed_articles (
    preprocessed_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    article_id VARCHAR(64) NOT NULL,
    cleaned_text LONGTEXT NOT NULL,
    tokens LONGTEXT,
    lemmatized_text LONGTEXT,
    word_count INT,
    preprocessing_timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    preprocessing_duration_sec FLOAT,
    FOREIGN KEY (article_id) REFERENCES raw_articles(article_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    UNIQUE KEY uq_article_preprocessing (article_id),
    INDEX idx_preprocessing_timestamp (preprocessing_timestamp DESC)
);

-- =====================================================
-- 4. Topics (Ontology)
-- All topic labels, fixed and versioned for traceability
-- =====================================================
CREATE TABLE IF NOT EXISTS topics (
    topic_id INT PRIMARY KEY,
    topic_label VARCHAR(100) NOT NULL,
    topic_keywords LONGTEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- =====================================================
-- 5. Topic Results Table (LDA Output)
-- Direct linkage to all relevant FKs/batches for analytics and auditing
-- =====================================================
CREATE TABLE IF NOT EXISTS topic_results (
    result_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    article_id VARCHAR(64) NOT NULL,
    preprocessed_id BIGINT NOT NULL,
    topic_id INT NOT NULL,
    confidence DECIMAL(8,6) NOT NULL,
    topic_distribution LONGTEXT,
    topic_keywords LONGTEXT,
    batch_id VARCHAR(64) NOT NULL, 
    classification_timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    model_version VARCHAR(20) DEFAULT '1.0',
    processing_duration_sec FLOAT,
    FOREIGN KEY (article_id) REFERENCES raw_articles(article_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (preprocessed_id) REFERENCES preprocessed_articles(preprocessed_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(topic_id),
    FOREIGN KEY (batch_id) REFERENCES batch_metrics(batch_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    UNIQUE KEY uq_preprocessed_classification (preprocessed_id),
    INDEX idx_classification_timestamp (classification_timestamp DESC, topic_id, confidence DESC),
    INDEX idx_batch_id_result (batch_id)
);

-- =====================================================
-- 6. Dashboard/BI View: Batch + Topic Metrics
-- One-line access for dashboarding, PowerBI direct query, or Streamlit
-- =====================================================
CREATE OR REPLACE VIEW vw_batch_topic_metrics AS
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
    tr.classification_timestamp
FROM batch_metrics b
JOIN topic_results tr ON b.batch_id = tr.batch_id
JOIN topics t ON tr.topic_id = t.topic_id;

-- Utility
SHOW TABLES;
SELECT COUNT(*) as topic_count FROM topics;
SELECT 'Schema created successfully' as status;
