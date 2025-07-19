import os
import json
import hashlib
import logging
import requests
import pandas as pd
from datetime import datetime, timedelta
from sql_connection import SQLConnectionManager
from threading import Thread
from preprocessing import preprocess_articles
from run_pipeline import run_topic_pipeline

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TimestampBasedNewsIngestion:
    def __init__(self, api_key, sql_connection_manager: SQLConnectionManager, timestamp_file='last_fetch_timestamp.json'):
        self.api_key = api_key
        self.sql_connection_manager = sql_connection_manager
        self.timestamp_file = timestamp_file
        self.url = "https://gnews.io/api/v4/search"
        self.default_query = "news"  # General query to fetch a wide variety of articles

    def _get_last_timestamp(self):
        if os.path.exists(self.timestamp_file):
            with open(self.timestamp_file, 'r') as f:
                data = json.load(f)
                return data.get('last_fetched_time')
        return (datetime.utcnow() - timedelta(minutes=30)).isoformat()

    def _update_last_timestamp(self, latest_time):
        with open(self.timestamp_file, 'w') as f:
            json.dump({'last_fetched_time': latest_time}, f)

    def fetch_latest_articles(self):
        from_time = self._get_last_timestamp()
        logger.info(f"Fetching news articles since {from_time}")

        params = {
            'q': self.default_query,
            'lang': 'en',
            'from': from_time,
            'sort_by': 'publishedAt',
            'apikey': self.api_key,
            'max': 100
        }

        try:
            response = requests.get(self.url, params=params)
            response.raise_for_status()
            articles = response.json().get("articles", [])

            if articles:
                latest_time = max([a['publishedAt'] for a in articles])
                self._update_last_timestamp(latest_time)

            logger.info(f"Fetched {len(articles)} new articles.")
            return articles
        except Exception as e:
            logger.error(f"❌ Error fetching articles: {e}")
            return []

    def store_raw_articles(self, articles):
        if not articles:
            return 0

        rows = []
        for article in articles:
            content = article.get('content') or ''
            article_id = str(abs(hash(article['url'])))
            content_hash = hashlib.sha256(content.encode('utf-8')).hexdigest()

            rows.append({
                'article_id': article_id,
                'title': article.get('title'),
                'link': article.get('url'),
                'creator': json.dumps(article.get('creator', [])),
                'keywords': json.dumps(article.get('keywords', [])),
                'description': article.get('description'),
                'content': content,
                'pubDate': article.get('publishedAt'),
                'pubDateTZ': '',
                'source_id': article.get('source', {}).get('id'),
                'source_name': article.get('source', {}).get('name'),
                'language': article.get('language'),
                'country': json.dumps(article.get('country', [])),
                'category': json.dumps(article.get('category', [])),
                'sentiment_positive': None,
                'sentiment_neutral': None,
                'sentiment_negative': None,
                'ingestion_timestamp': datetime.utcnow().isoformat(),
                'content_hash': content_hash
            })

        df = pd.DataFrame(rows)
        logger.info(f"Saving {len(df)} articles to raw_articles table")

        try:
            inserted = self.sql_connection_manager.bulk_insert_dataframe(
                df,
                table_name='raw_articles',
                if_exists='append'
            )
            return inserted
        except Exception as e:
            logger.error(f"❌ Error saving articles to database: {e}")
            return 0

    def run_initial_bootstrap(self):
        logger.info("🚀 Initial ingestion cycle started...")
        articles = self.fetch_latest_articles()
        self.store_raw_articles(articles)
        logger.info("✅ Initial ingestion complete.")

    def run_periodic_cycle_parallel(self):
        logger.info("🔁 Starting parallel ingestion and processing cycle...")

        def fetch_job():
            articles = self.fetch_latest_articles()
            self.store_raw_articles(articles)

        def processing_job():
            logger.info("🧹 Starting preprocessing pipeline...")
            preprocess_articles()
            logger.info("🔍 Running topic modeling pipeline...")
            run_topic_pipeline()

        # Create threads for fetching and processing
        fetch_thread = Thread(target=fetch_job)
        process_thread = Thread(target=processing_job)

        # Start both threads
        fetch_thread.start()
        process_thread.start()

        # Wait for both to finish
        fetch_thread.join()
        process_thread.join()

        logger.info("✅ Parallel cycle complete.")
