import os
import json
import hashlib
import logging
import requests
import pandas as pd
from datetime import datetime, timedelta
from database.sql_connection import SQLConnectionManager
from threading import Thread

# Import your main pipeline runner for processing
from pipeline.pipeline_runner import run_topic_pipeline  # (must support batch_id argument!)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BATCH_TRACK_FILE = "last_processed_batchid.txt"

class TimestampBasedNewsIngestion:
    """
    Encapsulates real-time news fetching, batch ID tracking, and ingestion.
    Fetch + process happen in parallel, as required by pipeline design.
    """
    def __init__(self, api_key, sql_connection_manager: SQLConnectionManager, timestamp_file='last_fetch_timestamp.json'):
        self.api_key = api_key
        self.sql_connection_manager = sql_connection_manager
        self.timestamp_file = timestamp_file
        self.url = "https://gnews.io/api/v4/search"
        self.default_query = "news"

    def _get_last_timestamp(self):
        """
        Return the UTC ISO timestamp to begin news fetch since last run.
        """
        if os.path.exists(self.timestamp_file):
            with open(self.timestamp_file, 'r') as f:
                data = json.load(f)
                return data.get('last_fetched_time')
        # fallback: 30 min before now
        return (datetime.utcnow() - timedelta(minutes=30)).isoformat()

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
        """
        Returns (articles, batch_id) tuple with all API-fetched news since last timestamp.
        """
        from_time = self._get_last_timestamp()
        current_batch_id = f"batch_{datetime.utcnow().strftime('%Y%m%dT%H%M')}"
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
            else:
                logger.info("No new articles fetched.")

            for art in articles:
                art['batch_id'] = current_batch_id

            # This batch_id will be used by the parallel processor
            self._set_last_processed_batch_id(current_batch_id)

            return articles, current_batch_id

        except Exception as e:
            logger.error(f"❌ Error fetching articles: {e}")
            return [], current_batch_id

    def store_raw_articles(self, articles):
        """
        Stores fetched raw articles into the raw_articles table in DB.
        Returns number of inserted articles.
        """
        if not articles:
            return 0

        records = []
        for article in articles:
            # Article ID by url hash; adjust hashing logic as needed
            content = article.get('content') or ''
            article_id = str(abs(hash(article.get('url'))))
            content_hash = hashlib.sha256(content.encode('utf-8')).hexdigest()

            records.append({
                'article_id': article_id,
                'batch_id': article.get('batch_id'),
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
                'article_hash': content_hash
            })
        df = pd.DataFrame(records)
        logger.info(f"Saving {len(df)} articles to raw_articles table.")

        try:
            # If using MySQL, append using pandas.to_sql, ignore duplicates by DB schema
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
        """
        For first-time filling or recovery:
        Fetch and persist all recent news since last timestamp, then process.
        """
        logger.info("🚀 Initial ingestion cycle started...")
        articles, batch_id = self.fetch_latest_articles()
        n = self.store_raw_articles(articles)
        logger.info(f"✅ Initial bootstrap: {n} articles for batch {batch_id}.")

    def run_periodic_cycle_parallel(self):
        """
        The core 20-min interval function:
        1. Fetch new articles/batch for the current window (in a thread)
        2. In *parallel*, process the previous batch (in a thread)
        """
        logger.info("🔁 Starting parallel ingestion and processing cycle...")

        # --- Thread to fetch and store new batch
        def fetcher():
            articles, batch_id = self.fetch_latest_articles()
            n = self.store_raw_articles(articles)
            logger.info(f"✅ {n} raw articles for batch {batch_id} saved.")

        # --- Thread to process previous batch (preprocessing + modeling)
        def processor():
            prev_batch_id = self._get_previous_batch_id()
            if not prev_batch_id:
                logger.warning("No previous batch_id found. Skipping processing thread.")
                return
            logger.info(f"🧹 Preprocessing/modeling previous batch {prev_batch_id}...")
            # You must ensure run_topic_pipeline(batch_id=prev_batch_id) is implemented!
            run_topic_pipeline(batch_id=prev_batch_id)
            logger.info(f"✅ Processing complete for {prev_batch_id}")

        fetch_thread = Thread(target=fetcher)
        process_thread = Thread(target=processor)

        # Start both in parallel
        process_thread.start()
        fetch_thread.start()
        process_thread.join()
        fetch_thread.join()

        logger.info("✅ Parallel cycle complete (fetch + process).")

# ------------------
# For CLI ad-hoc testing only (do not use in deployment scheduler)
# ------------------
# if __name__ == "__main__":
#     from dotenv import load_dotenv
#     load_dotenv("config/.env")
#     api_key = os.getenv("NEWS_API_KEY")
#     if not api_key:
#         logger.error("❌ NEWS_API_KEY not found in environment.")
#         exit(1)

#     from database.sql_connection import create_connection_from_config
#     conn = create_connection_from_config()
#     ingestor = TimestampBasedNewsIngestion(api_key, conn)
#     ingestor.run_periodic_cycle_parallel()
