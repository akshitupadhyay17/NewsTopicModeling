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
from typing import List, Tuple, Optional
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
        self.default_query = "current stock price news"

    def fetch_and_store_latest_news(self, since_timestamp: str = None) -> Optional[str]:
        """Fetch and store latest news articles using timestamp"""
        try:
            logger.info(f"📡 Fetching news since: {since_timestamp}")
            
            # Fetch articles from API
            articles = self._fetch_articles_from_api(since_timestamp)
            
            if not articles:
                logger.info("📭 No new articles found")
                return None
            
            # Generate batch ID
            batch_id = self._generate_batch_id()
            
            # Store articles with batch ID
            stored_count = self._store_articles_batch(articles, batch_id)
            
            if stored_count > 0:
                logger.info(f"✅ Stored {stored_count} articles in batch {batch_id}")
                return batch_id
            else:
                logger.warning("⚠️ No articles were stored")
                return None
                
        except Exception as e:
            logger.exception(f"❌ Error fetching news: {e}")
            return None

    def _fetch_articles_from_api(self, since_timestamp: str = None) -> List[dict]:
        """Fetch articles from NewsAPI with timestamp filtering"""
        params = {
            "q": self.default_query,
            "language": "en",
            "sortBy": "publishedAt",
            "apiKey": self.api_key,
            "pageSize": 100,
        }
        
        # Only add 'from' parameter if timestamp is provided and not too recent
        if since_timestamp:
            try:
                # Parse timestamp and check if it's not too recent (NewsAPI limitation)
                ts_dt = datetime.fromisoformat(since_timestamp.replace('Z', '+00:00'))
                now = datetime.now(timezone.utc)
                
                # NewsAPI doesn't allow timestamps less than 1 hour ago for free tier
                if (now - ts_dt).total_seconds() > 3600:  # 1 hour
                    params["from"] = since_timestamp
                    logger.info(f"📅 Using API timestamp filter: {since_timestamp}")
                else:
                    logger.info("⏰ Timestamp too recent for NewsAPI, fetching latest articles")
            except Exception as e:
                logger.warning(f"⚠️ Invalid timestamp format: {e}")
        
        try:
            logger.info(f"🌐 Making API request to: {self.url}")
            logger.info(f"📋 Parameters: {dict(params, apiKey=f'{self.api_key[:8]}***')}")
            
            response = requests.get(self.url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get("status") != "ok":
                logger.error(f"❌ API returned error: {data.get('message', 'Unknown error')}")
                return []
            
            articles = data.get("articles", [])
            logger.info(f"📰 Fetched {len(articles)} articles from API")
            
            # For first run or recent timestamps, return all articles
            if not since_timestamp or (datetime.now(timezone.utc) - datetime.fromisoformat(since_timestamp.replace('Z', '+00:00'))).total_seconds() < 7200:  # 2 hours
                logger.info(f"🆕 First run or recent timestamp - returning all {len(articles)} articles")
                return articles
            
            # Filter articles by timestamp for subsequent runs
            if since_timestamp and articles:
                filtered_articles = []
                since_dt = datetime.fromisoformat(since_timestamp.replace('Z', '+00:00'))
                
                for article in articles:
                    try:
                        pub_date = datetime.fromisoformat(article.get("publishedAt", "").replace('Z', '+00:00'))
                        if pub_date > since_dt:
                            filtered_articles.append(article)
                    except:
                        # Include article if date parsing fails
                        filtered_articles.append(article)
                
                logger.info(f"🔍 Filtered to {len(filtered_articles)} new articles")
                return filtered_articles
            
            return articles
            
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ API request failed: {e}")
            return []
        except Exception as e:
            logger.error(f"❌ API fetch failed: {e}")
            return []

    def _generate_batch_id(self) -> str:
        """Generate unique batch ID"""
        return f"batch_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}"

    def _store_articles_batch(self, articles: List[dict], batch_id: str) -> int:
        """Store articles in database with batch ID"""
        if not articles:
            return 0
        
        # Add batch_id and article_id to each article
        for article in articles:
            article["batch_id"] = batch_id
            article["article_id"] = hashlib.md5(
                (article.get("title", "") + article.get("url", "")).encode()
            ).hexdigest()
        
        return self.store_raw_articles(articles)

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
        return data.get("last_fetched_time") or (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()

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

    def fetch_latest_articles(self) -> Tuple[List[dict], str]:
        """Legacy method for backward compatibility"""
        from_time = self._get_last_timestamp()
        batch_id = self._generate_batch_id()
        logger.info(f"Fetching news since {from_time}...")
        
        articles = self._fetch_articles_from_api(from_time)
        
        if not articles:
            logger.info("No new articles fetched.")
            return [], batch_id
        
        # Update timestamps and add batch_id
        if articles:
            latest_time = max(a["publishedAt"] for a in articles if a.get("publishedAt"))
            self._update_last_timestamp(latest_time)
            self._set_last_processed_batch_id(batch_id)
            
            for art in articles:
                art["batch_id"] = batch_id
        
        logger.info(f"Fetched {len(articles)} articles.")
        return articles, batch_id

    # --- Store Articles to DB ---
    def store_raw_articles(self, articles: List[dict]) -> int:
        if not articles:
            logger.info("⚠️ No articles to store")
            return 0

        records = []
        for article in articles:
            # Clean text content
            content = remove_emojis(article.get("content") or "")
            title = remove_emojis(article.get("title") or "")
            description = remove_emojis(article.get("description") or "")
            
            # Generate article ID from URL hash
            article_id = hashlib.md5(article.get("url", "").encode()).hexdigest()
            
            # Generate content hash for deduplication
            content_hash = hashlib.sha256(content.encode()).hexdigest()

            records.append({
                "article_id": article_id,
                "batch_id": article.get("batch_id"),
                "title": title,
                "url": article.get("url"),
                "creator": json.dumps(article.get("author", [])) if article.get("author") else "[]",
                "keywords": json.dumps([]),  # NewsAPI doesn't provide keywords
                "description": description,
                "content": content,
                "pubDate": article.get("publishedAt"),
                "pubDateTZ": "",
                "source_id": article.get("source", {}).get("id"),
                "source_name": article.get("source", {}).get("name"),
                "language": article.get("language", "en"),
                "country": json.dumps([]),  # NewsAPI doesn't provide country
                "category": json.dumps([]),  # NewsAPI doesn't provide category
                "sentiment_positive": None,
                "sentiment_neutral": None,
                "sentiment_negative": None,
                "ingestion_timestamp": datetime.now(timezone.utc).isoformat(),
                "article_hash": content_hash
            })

        df = pd.DataFrame(records)
        total_count = len(df)
        logger.info(f"🧹 Running deduplication on {total_count} incoming articles...")

        # Run deduplication
        deduplicated_df = deduplicate_against_recent_batches(df)
        unique_count = len(deduplicated_df)
        duplicate_count = total_count - unique_count
        logger.info(f"🔍 Deduplication result → Total: {total_count}, Removed: {duplicate_count}, To Insert: {unique_count}")

        if unique_count == 0:
            logger.warning("🚫 No unique articles left to insert after deduplication.")
            return 0

        try:
            deduplicated_df.to_sql(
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
        """Bootstrap initial data"""
        logger.info("🔧 Running initial bootstrap ingestion...")
        articles, batch_id = self.fetch_latest_articles()
        n = self.store_raw_articles(articles)
        logger.info(f"✅ Bootstrap complete: {n} articles stored in batch {batch_id}")
        return batch_id

    def run_periodic_cycle_parallel(self):
        """Run periodic cycle with parallel fetch and process"""
        logger.info("🔁 Running periodic ingestion + processing cycle...")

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
    ingestor = TimestampBasedNewsIngestion(api_key, conn)
    ingestor.run_periodic_cycle_parallel()
