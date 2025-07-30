import os
import sys
<<<<<<< HEAD
=======
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
import json
import hashlib
import logging
import requests
import pandas as pd
<<<<<<< HEAD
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
=======
from datetime import datetime, timezone, timedelta
from database.sql_connection import SQLConnectionManager
from threading import Thread
from pipeline.pipeline_runner import run_topic_pipeline  # Ensure it supports batch_id
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3

# --- Path Setup ---
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# --- Internal Imports ---
from database.sql_connection import SQLConnectionManager, create_connection_from_config
from pipeline.pipeline_runner import run_topic_pipeline  # Requires batch_id as argument

# --- Constants ---
BATCH_TRACK_FILE = "last_processed_batchid.txt"
TIMESTAMP_FILE = "last_fetch_timestamp.json"

# --- Logger Setup ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# --- Emoji Removal Utility ---
def remove_emojis(text: str) -> str:
    if not isinstance(text, str):
        return text
    emoji_pattern = re.compile(
        "[" 
        u"\U0001F600-\U0001F64F"  # emoticons
        u"\U0001F300-\U0001F5FF"  # symbols & pictographs
        u"\U0001F680-\U0001F6FF"  # transport & map
        u"\U0001F1E0-\U0001F1FF"  # flags
        u"\U00002700-\U000027BF"  # Dingbats
        u"\U000024C2-\U0001F251"  # enclosed characters
        "]+", flags=re.UNICODE
    )
    return emoji_pattern.sub(r'', text)

# --- Ingestion Class ---
class TimestampBasedNewsIngestion:
<<<<<<< HEAD
    def __init__(self, api_key: str, sql_connection_manager: SQLConnectionManager):
        self.api_key = api_key
        self.sql_connection_manager = sql_connection_manager
        self.url = "https://newsapi.org/v2/everything"
        self.default_query = "technology"

    # --- Timestamp / Batch ID Management ---
    def _read_json_file(self, file_path: str, default: dict) -> dict:
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r') as f:
                    return json.load(f)
            except json.JSONDecodeError:
                logger.warning(f"Corrupted JSON in {file_path}. Resetting.")
        return default
=======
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
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3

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

<<<<<<< HEAD
    # --- Fetch News ---
    def fetch_latest_articles(self) -> Tuple[List[dict], str]:
        from_time = self._get_last_timestamp()
        batch_id = f"batch_{datetime.utcnow().strftime('%Y%m%dT%H%M')}"
        logger.info(f"Fetching news since {from_time}...")

        params = {
            "q": self.default_query,
            "language": "en",
            "from": from_time,
            "sortBy": "publishedAt",
            "apiKey": self.api_key,
            "pageSize": 100,
        }

        try:
            response = requests.get(self.url, params=params)
            response.raise_for_status()
            articles = response.json().get("articles", [])
=======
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

>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
        except Exception as e:
            logger.error(f"Failed to fetch news: {e}")
            return [], batch_id

<<<<<<< HEAD
=======
    def store_raw_articles(self, articles):
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
        if not articles:
            logger.info("No new articles fetched.")
            return [], batch_id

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
<<<<<<< HEAD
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
=======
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
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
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
<<<<<<< HEAD
        logger.info("🔧 Running initial bootstrap ingestion...")
=======
        logger.info("🚀 Initial ingestion cycle started...")
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
        articles, batch_id = self.fetch_latest_articles()
        n = self.store_raw_articles(articles)
        logger.info(f"✅ Bootstrap complete: {n} articles stored in batch {batch_id}")

    def run_periodic_cycle_parallel(self):
<<<<<<< HEAD
        logger.info("🔁 Running 20-min parallel ingestion + processing cycle...")
=======
        logger.info("🔁 Starting parallel ingestion and processing cycle...")
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3

        def fetcher():
            articles, batch_id = self.fetch_latest_articles()
            n = self.store_raw_articles(articles)
            logger.info(f"📰 Stored {n} articles in batch {batch_id}.")

        def processor():
            prev_batch_id = self._get_previous_batch_id()
            if not prev_batch_id:
<<<<<<< HEAD
                logger.warning("⚠️ No previous batch_id to process.")
                return
            logger.info(f"🧠 Processing batch {prev_batch_id}...")
=======
                logger.warning("⚠️ No previous batch_id found. Skipping processing thread.")
                return
            logger.info(f"🧹 Processing previous batch {prev_batch_id}...")
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
            run_topic_pipeline(batch_id=prev_batch_id)
            logger.info(f"✅ Completed processing for batch {prev_batch_id}")

        t1 = Thread(target=fetcher)
        t2 = Thread(target=processor)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

<<<<<<< HEAD
        logger.info("✅ Cycle complete: Fetch + Process")
=======
        process_thread.start()
        fetch_thread.start()
        process_thread.join()
        fetch_thread.join()
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3

# --- CLI Entrypoint ---
if __name__ == "__main__":
    from dotenv import load_dotenv
    env_path = os.path.join(os.path.dirname(__file__), "..", "config", ".env")
    load_dotenv(dotenv_path=env_path)

<<<<<<< HEAD
    api_key = os.getenv("NEWS_API_KEY")
    if not api_key:
        logger.error("❌ NEWS_API_KEY missing from environment.")
        sys.exit(1)

    conn = create_connection_from_config()
    TimestampBasedNewsIngestion(api_key, conn).run_periodic_cycle_parallel()
=======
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
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
