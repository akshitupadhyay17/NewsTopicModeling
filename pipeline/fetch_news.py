import os
import sys
import json
import hashlib
import logging
import requests
import pandas as pd
import re
import io
from datetime import datetime, timezone, timedelta
from threading import Thread
from typing import List, Tuple
from pipeline.deduplication import deduplicate_against_recent_batches

# --- Fix stdout for emoji compatibility ---
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
if sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# --- Path Setup ---
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# --- Internal Imports ---
from database.sql_connection import SQLConnectionManager, create_connection_from_config
from pipeline.pipeline_runner import run_topic_pipeline

# --- Constants ---
BATCH_TRACK_FILE = "last_processed_batchid.txt"
TIMESTAMP_FILE = "last_fetch_timestamp.json"

# --- Logger Setup ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# --- Utility Functions ---
def remove_emojis(text):
    """Remove emojis and special characters from text"""
    if not text:
        return ""
    # Remove emojis and non-ASCII characters
    return re.sub(r'[^\x00-\x7F]+', '', text)

# --- Ingestion Class ---
class TimestampBasedNewsIngestion:
    def __init__(self, api_key: str, sql_connection_manager: SQLConnectionManager):
        self.api_key = api_key
        self.sql_connection_manager = sql_connection_manager
        self.url = "https://newsapi.org/v2/everything"
        self.default_query = "technology"

    # --- Add missing method for scheduler compatibility ---
    def fetch_and_store_latest_news(self, since_timestamp: str = None) -> str:
        """
        Fetch and store latest news. Returns batch_id if successful, None otherwise.
        This method is called by the scheduler.
        """
        try:
            if since_timestamp:
                # Update internal timestamp if provided
                self._update_last_timestamp(since_timestamp)
            
            articles, batch_id = self.fetch_latest_articles()
            if articles:
                count = self.store_raw_articles(articles)
                if count > 0:
                    logger.info(f"✅ Scheduler: Stored {count} articles in batch {batch_id}")
                    return batch_id
            return None
        except Exception as e:
            logger.exception(f"❌ Scheduler fetch failed: {e}")
            return None

    # --- Timestamp / Batch ID Management ---
    def _read_json_file(self, file_path: str, default: dict) -> dict:
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r') as f:
                    return json.load(f)
            except json.JSONDecodeError:
                logger.warning(f"Corrupted JSON in {file_path}. Resetting.")
        return default

    def _write_json_file(self, file_path: str, data: dict):
        with open(file_path, 'w') as f:
            json.dump(data, f)

    def _get_last_timestamp(self) -> str:
        data = self._read_json_file(TIMESTAMP_FILE, {})
        return data.get("last_fetched_time") or (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()

    def _update_last_timestamp(self, timestamp_str: str):
        self._write_json_file(TIMESTAMP_FILE, {"last_fetched_time": timestamp_str})

    def _get_previous_batch_id(self) -> str:
        if os.path.exists(BATCH_TRACK_FILE):
            with open(BATCH_TRACK_FILE) as f:
                return f.read().strip()
        return ""

    def _set_last_processed_batch_id(self, batch_id: str):
        with open(BATCH_TRACK_FILE, "w") as f:
            f.write(batch_id)

    # --- Fetch News ---
    def fetch_latest_articles(self) -> Tuple[List[dict], str]:
     from_time = self._get_last_timestamp()
     batch_id = f"batch_{datetime.utcnow().strftime('%Y%m%dT%H%M')}"
     logger.info(f"Fetching news since {from_time}...")
    
     params = {
         "q": "python OR technology OR AI OR software",  # Broader query
         "language": "en",
         "sortBy": "publishedAt",
         "apiKey": self.api_key,
         "pageSize": 100,
     }
     # Remove the 'from' parameter that's causing issues
     # "from": from_time,
    
     try:
         response = requests.get(self.url, params=params)
         response.raise_for_status()
         articles = response.json().get("articles", [])
     except Exception as e:
         logger.error(f"Failed to fetch news: {e}")
         return [], batch_id
    
     if not articles:
         logger.info("No new articles fetched.")
         return [], batch_id
    
     # Filter articles by timestamp manually if needed
     if articles:
         latest_time = max(a["publishedAt"] for a in articles)
         self._update_last_timestamp(latest_time)
         self._set_last_processed_batch_id(batch_id)
    
         for art in articles:
             art["batch_id"] = batch_id
    
     logger.info(f"Fetched {len(articles)} articles.")
     return articles, batch_id

    # --- Store Articles to DB ---
    def store_raw_articles(self, articles: List[dict]) -> int:
        if not articles:
            logger.info("⚠️ No article to store")
            return 0

        records = []
        for article in articles:
            content = remove_emojis(article.get("content") or "")
            title = remove_emojis(article.get("title") or "")
            description = remove_emojis(article.get("description") or "")
            article_id = str(abs(hash(article.get("url"))))
            content_hash = hashlib.sha256(content.encode()).hexdigest()

            records.append({
                "article_id": article_id,
                "batch_id": article["batch_id"],
                "title": title,
                "url": article.get("url"),
                "creator": json.dumps(article.get("creator", [])),
                "keywords": json.dumps(article.get("keywords", [])),
                "description": description,
                "content": content,
                "pubDate": article.get("publishedAt"),
                "pubDateTZ": "",
                "source_id": article.get("source", {}).get("id"),
                "source_name": article.get("source", {}).get("name"),
                "language": article.get("language"),
                "country": json.dumps(article.get("country", [])),
                "category": json.dumps(article.get("category", [])),
                "sentiment_positive": None,
                "sentiment_neutral": None,
                "sentiment_negative": None,
                "ingestion_timestamp": datetime.now(timezone.utc).isoformat(),
                "article_hash": content_hash
            })

        df = pd.DataFrame(records)
        total_count = len(df)
        logger.info(f"🧹 Running deduplication on {total_count} incoming articles...")

        deduplicate_df = deduplicate_against_recent_batches(df)
        unique_count = len(deduplicate_df)
        duplicate_count = total_count - unique_count
        logger.info(f"🔍 Deduplication result → Total: {total_count}, Removed: {duplicate_count}, To Insert: {unique_count}")

        if unique_count == 0:
            logger.warning("🚫 No unique articles left to insert after deduplication.")
            return 0

        try:
            deduplicate_df.to_sql(
                "raw_articles",
                self.sql_connection_manager.engine,
                index=False,
                if_exists="append",
                method="multi"
            )
            logger.info(f"✅ Successfully inserted {unique_count} new articles into raw_articles.")
            return unique_count
        except Exception as e:
            logger.error(f"❌ Database insertion failed: {e}")
            return 0

    # --- Execution Entry Points ---
    def run_initial_bootstrap(self):
        logger.info("🔧 Running initial bootstrap ingestion...")
        articles, batch_id = self.fetch_latest_articles()
        n = self.store_raw_articles(articles)
        logger.info(f"✅ Bootstrap complete: {n} articles stored in batch {batch_id}")
        return batch_id  # Return the batch_id instead of None

    def run_periodic_cycle_parallel(self):
        logger.info("🔁 Running 20-min parallel ingestion + processing cycle...")

        def fetcher():
            articles, batch_id = self.fetch_latest_articles()
            n = self.store_raw_articles(articles)
            logger.info(f"📰 Stored {n} articles in batch {batch_id}.")

        def processor():
            prev_batch_id = self._get_previous_batch_id()
            if not prev_batch_id:
                logger.warning("⚠️ No previous batch_id to process.")
                return
            logger.info(f"🧠 Processing batch {prev_batch_id}...")
            run_topic_pipeline(batch_id=prev_batch_id)
            logger.info(f"✅ Completed processing for batch {prev_batch_id}")

        t1 = Thread(target=fetcher)
        t2 = Thread(target=processor)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        logger.info("✅ Cycle complete: Fetch + Process")

# --- CLI Entrypoint ---
if __name__ == "__main__":
    from dotenv import load_dotenv
    env_path = os.path.join(os.path.dirname(__file__), "..", "config", ".env")
    load_dotenv(dotenv_path=env_path)

    api_key = os.getenv("NEWS_API_KEY")
    if not api_key:
        logger.error("❌ NEWS_API_KEY missing from environment.")
        sys.exit(1)

    conn = create_connection_from_config()
    TimestampBasedNewsIngestion(api_key, conn).run_periodic_cycle_parallel()
