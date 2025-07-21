import os
import json
import hashlib
import logging
import requests
import pandas as pd
from datetime import datetime, timedelta
from database.sql_connection import SQLConnectionManager
from threading import Thread

# Uncomment these and ensure correct paths!
# from scripts.preprocessing import preprocess_articles
from scripts.run_pipeline import run_topic_pipeline

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BATCH_TRACK_FILE = "last_processed_batchid.txt"

class TimestampBasedNewsIngestion:
    def __init__(self, api_key, sql_connection_manager: SQLConnectionManager, timestamp_file='last_fetch_timestamp.json'):
        self.api_key = api_key
        self.sql_connection_manager = sql_connection_manager
        self.timestamp_file = timestamp_file
        self.url = "https://gnews.io/api/v4/search"
        self.default_query = "news"
        
    def _get_last_timestamp(self):
        if os.path.exists(self.timestamp_file):
            with open(self.timestamp_file, 'r') as f:
                data = json.load(f)
                return data.get('last_fetched_time')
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

            # Attach batch_id to all articles
            for art in articles:
                art['batch_id'] = current_batch_id

            # Write the new batch ID after fetch so processing thread knows what's "current"
            self._set_last_processed_batch_id(current_batch_id)

            return articles, current_batch_id
        except Exception as e:
            logger.error(f"❌ Error fetching articles: {e}")
            return [], current_batch_id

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
                'batch_id': article.get('batch_id'), # track batch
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

        df = pd.DataFrame(rows)
        logger.info(f"Saving {len(df)} articles to raw_articles table")

        # --- Use to_sql directly or your custom bulk_insert_dataframe if present
        try:
            inserted = df.to_sql(
                'raw_articles',
                self.sql_connection_manager.engine,
                index=False,
                if_exists='append',
                method='multi'
            )
            return inserted
        except Exception as e:
            logger.error(f"❌ Error saving articles to database: {e}")
            return 0

    def run_initial_bootstrap(self):
        logger.info("🚀 Initial ingestion cycle started...")
        articles, batch_id = self.fetch_latest_articles()
        self.store_raw_articles(articles)
        logger.info(f"✅ Initial ingestion complete for batch {batch_id}.")

    def run_periodic_cycle_parallel(self):
        logger.info("🔁 Starting parallel ingestion and processing cycle...")

        def fetch_job():
            articles, batch_id = self.fetch_latest_articles()
            self.store_raw_articles(articles)
            logger.info(f"✅ Raw articles for batch {batch_id} saved.")

        def processing_job():
            prev_batch_id = self._get_previous_batch_id()
            if not prev_batch_id:
                logger.warning("No previous batch_id found. Skipping processing.")
                return
            logger.info(f"🧹 Starting preprocessing pipeline on batch {prev_batch_id}...")
            # Filtering and processing should be batch_id-based inside your functions
            # preprocess_articles(batch_id=prev_batch_id)
            run_topic_pipeline(batch_id=prev_batch_id) # You need to ensure your run_pipeline supports this!
            logger.info(f"✅ Preprocessing & topic modeling complete for batch {prev_batch_id}.")

        # Create threads for fetching and (previous) batch processing
        fetch_thread = Thread(target=fetch_job)
        process_thread = Thread(target=processing_job)

        # Start both threads
        process_thread.start()
        fetch_thread.start()
        process_thread.join()
        fetch_thread.join()

        logger.info("✅ Parallel cycle complete (fetch & process).")

#### only use for testing pupose when not using scheduler



# if __name__ == "__main__":
#     from database.sql_connection import create_connection_from_config
#     api_key = os.getenv("NEWS_API_KEY")
#     if not api_key:
#         logger.error("❌ NEWS_API_KEY is missing in environment.")
#         exit(1)

#     conn = create_connection_from_config()
#     ingestor = TimestampBasedNewsIngestion(api_key, sql_connection_manager=conn)
#     ingestor.run_periodic_cycle_parallel()