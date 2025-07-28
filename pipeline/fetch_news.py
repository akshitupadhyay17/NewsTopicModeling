import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import json
import hashlib
import logging
import requests
import pandas as pd
from datetime import datetime, timezone, timedelta
from database.sql_connection import SQLConnectionManager
from threading import Thread
from pipeline.pipeline_runner import run_topic_pipeline  # Ensure it supports batch_id

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BATCH_TRACK_FILE = "last_processed_batchid.txt"

class TimestampBasedNewsIngestion:
    def __init__(self, api_key, sql_connection_manager: SQLConnectionManager, timestamp_file='last_fetch_timestamp.json'):
        self.api_key = api_key
        self.sql_connection_manager = sql_connection_manager
        self.timestamp_file = timestamp_file
        self.url = "https://newsapi.org/v2/everything"
        self.default_query = "india"

    def _get_last_timestamp(self):
        if os.path.exists(self.timestamp_file):
            with open(self.timestamp_file, 'r') as f:
                data = json.load(f)
                return data.get('last_fetched_time')
        return (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()

    def _update_last_timestamp(self, latest_time):
        with open(self.timestamp_file, 'w') as f:
            json.dump({'last_fetched_time': latest_time}, f)

    def _get_previous_batch_id(self):
        if os.path.exists(BATCH_TRACK_FILE):
            with open(BATCH_TRACK_FILE) as f:
                return f.read().strip()
        return None

    def _set_last_processed_batch_id(self, batch_id):
        with open(BATCH_TRACK_FILE, "w") as f:
            f.write(batch_id)

    def fetch_latest_articles(self):
        from_time = self._get_last_timestamp()
        current_batch_id = f"batch_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M')}"
        logger.info(f"Fetching news articles since {from_time}")

        params = {
            'apiKey': self.api_key,
            'q': self.default_query,
            'language': 'en',
            'from': from_time,
            'sortBy': 'publishedAt',
            'pageSize': 100,
            'page': 1
        }

        articles = []

        try:
            while True:
                response = requests.get(self.url, params=params)
                logger.info(f"📡 Requesting page {params['page']}: {response.url}")
                logger.info(f"Status code: {response.status_code}")
                response.raise_for_status()

                data = response.json()

                if "articles" not in data:
                    logger.error(f"❌ Malformed response: {data}")
                    break

                batch = data["articles"]
                if not batch:
                    break

                articles.extend(batch)

                if len(batch) < params["pageSize"]:
                    break
                params["page"] += 1

            filtered_articles = [
                a for a in articles
                if a.get("publishedAt") and a["publishedAt"] >= from_time
            ]

            if filtered_articles:
                latest_time = max(a["publishedAt"] for a in filtered_articles if a.get("publishedAt"))
                self._update_last_timestamp(latest_time)
                logger.info(f"✅ Fetched {len(filtered_articles)} new articles.")
            else:
                logger.info("⚠️ No new articles fetched.")

            for art in filtered_articles:
                art["batch_id"] = current_batch_id

            self._set_last_processed_batch_id(current_batch_id)
            return filtered_articles, current_batch_id

        except Exception as e:
            logger.error(f"❌ Error fetching articles: {e}")
            return [], current_batch_id

    def store_raw_articles(self, articles):
        if not articles:
            return 0

        records = []
        for article in articles:
            content = article.get('content') or ''
            article_id = str(abs(hash(article.get('url'))))
            content_hash = hashlib.sha256(content.encode('utf-8')).hexdigest()

            records.append({
                'article_id': article_id,
                'batch_id': article.get('batch_id'),
                'title': article.get('title'),
                'link': article.get('url'),
                'creator': json.dumps(article.get('author', [])) if article.get('author') else '[]',
                'keywords': '[]',  # NewsAPI does not provide
                'description': article.get('description'),
                'content': content,
                'pubDate': article.get('publishedAt'),
                'pubDateTZ': '',
                'source_id': '',  # NewsAPI does not provide
                'source_name': article.get('source', {}).get('name'),
                'language': 'en',
                'country': '[]',
                'category': '[]',
                'sentiment_positive': None,
                'sentiment_neutral': None,
                'sentiment_negative': None,
                'ingestion_timestamp': datetime.utcnow().isoformat(),
                'article_hash': content_hash
            })

        df = pd.DataFrame(records)
        logger.info(f"📦 Saving {len(df)} articles to raw_articles table.")

        try:
            df.to_sql(
                'raw_articles',
                self.sql_connection_manager.engine,
                index=False,
                if_exists='append',
                method='multi'
            )
            return len(df)
        except Exception as e:
            logger.error(f"❌ Error saving articles to database: {e}")
            return 0

    def run_initial_bootstrap(self):
        logger.info("🚀 Initial ingestion cycle started...")
        articles, batch_id = self.fetch_latest_articles()
        n = self.store_raw_articles(articles)
        logger.info(f"✅ Initial bootstrap: {n} articles for batch {batch_id}.")

    def run_periodic_cycle_parallel(self):
        logger.info("🔁 Starting parallel ingestion and processing cycle...")

        def fetcher():
            articles, batch_id = self.fetch_latest_articles()
            n = self.store_raw_articles(articles)
            logger.info(f"✅ {n} raw articles for batch {batch_id} saved.")

        def processor():
            prev_batch_id = self._get_previous_batch_id()
            if not prev_batch_id:
                logger.warning("⚠️ No previous batch_id found. Skipping processing thread.")
                return
            logger.info(f"🧹 Processing previous batch {prev_batch_id}...")
            run_topic_pipeline(batch_id=prev_batch_id)
            logger.info(f"✅ Processing complete for {prev_batch_id}")

        fetch_thread = Thread(target=fetcher)
        process_thread = Thread(target=processor)

        process_thread.start()
        fetch_thread.start()
        process_thread.join()
        fetch_thread.join()

        logger.info("✅ Parallel cycle complete (fetch + process).")

# ------------------------
# CLI testing only
# ------------------------
if __name__ == "__main__":
    from dotenv import load_dotenv
    base_dir = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(base_dir, "..", "config", ".env")
    load_dotenv(env_path)

    api_key = os.getenv("NEWS_API_KEY")
    if not api_key:
        print("❌ NEWS_API_KEY not found in environment.")
        exit(1)

    from database.sql_connection import create_connection_from_config
    conn = create_connection_from_config()
    ingestor = TimestampBasedNewsIngestion(api_key, conn)
    ingestor.run_periodic_cycle_parallel()
