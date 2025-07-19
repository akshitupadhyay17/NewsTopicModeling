-- =====================================================
-- Essential MySQL Schema for Topic Modeling Pipeline
-- Optimized for your exact workflow: NewsAPI/GNews → raw_articles → preprocessed_articles → topic_results
-- =====================================================

CREATE DATABASE IF NOT EXISTS TopicModelingDB;
USE TopicModelingDB;

-- =====================================================
-- CORE WORKFLOW TABLES
-- =====================================================

-- 1. Raw articles (stores NewsAPI/GNews JSON responses)
CREATE TABLE IF NOT EXISTS raw_articles (
    article_id VARCHAR(64) PRIMARY KEY,             -- Unique hash from article URL
    title TEXT,
    link TEXT,
    creator TEXT,                                   -- JSON string (array)
    keywords TEXT,                                  -- JSON string (array)
    description TEXT,
    content LONGTEXT,
    pubDate DATETIME,
    pubDateTZ VARCHAR(16),
    source_id VARCHAR(128),
    source_name VARCHAR(128),
    language VARCHAR(32),
    country TEXT,                                   -- JSON string (array)
    category TEXT,                                  -- JSON string (array)
    sentiment_positive FLOAT,
    sentiment_neutral FLOAT,
    sentiment_negative FLOAT,
    ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Preprocessed articles (stores cleaned text)
CREATE TABLE IF NOT EXISTS preprocessed_articles (
    preprocessed_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    article_id VARCHAR(64) NOT NULL,
    cleaned_text LONGTEXT NOT NULL,
    tokens LONGTEXT,
    lemmatized_text LONGTEXT,
    word_count INT,
    preprocessing_timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    preprocessing_duration_ms INT,

    FOREIGN KEY (article_id) REFERENCES raw_articles(article_id) ON DELETE CASCADE,
    UNIQUE KEY UQ_article_preprocessing (article_id),
    INDEX IX_preprocessing_timestamp (preprocessing_timestamp DESC)
);

-- 3. Topics master table
CREATE TABLE IF NOT EXISTS topics (
    topic_id INT PRIMARY KEY,
    topic_label VARCHAR(100) NOT NULL,
    topic_keywords LONGTEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 4. Topic results (stores LDA model output)
CREATE TABLE IF NOT EXISTS topic_results (
    result_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    article_id VARCHAR(64) NOT NULL,
    preprocessed_id BIGINT NOT NULL,
    topic_id INT NOT NULL,
    confidence DECIMAL(8,6) NOT NULL,
    topic_distribution LONGTEXT,
    topic_keywords LONGTEXT,
    classification_timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    model_version VARCHAR(20) DEFAULT '1.0',
    processing_duration_ms INT,

    FOREIGN KEY (article_id) REFERENCES raw_articles(article_id) ON DELETE CASCADE,
    FOREIGN KEY (preprocessed_id) REFERENCES preprocessed_articles(preprocessed_id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(topic_id),
    UNIQUE KEY UQ_preprocessed_classification (preprocessed_id),
    INDEX IX_classification_timestamp (classification_timestamp DESC, topic_id, confidence DESC)
);


SHOW TABLES;
SELECT COUNT(*) as topic_count FROM topics;
SELECT 'Schema created successfully' as status;
