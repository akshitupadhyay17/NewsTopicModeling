import os
import sys
import time
import json
import threading
import logging
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

# --- Path Setup ---
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(PROJECT_ROOT)

# --- Local Imports ---
from utils.file_utils import (
    get_last_timestamp,
    save_last_timestamp,
    get_last_batch_id,
    save_last_batch_id
)
from pipeline.fetch_news import TimestampBasedNewsIngestion
from pipeline.pipeline_runner import run_topic_pipeline
from database.sql_connection import create_connection_from_config
from log_config import setup_logger

# --- Constants ---
ENV_PATH = os.path.join(PROJECT_ROOT, "config", ".env")
LOG_DIR = os.path.join(PROJECT_ROOT, "logs")
EVENT_LOG_PATH = os.path.join(LOG_DIR, "pipeline_events.json")
TIMESTAMP_TRACKER_PATH = os.path.join(PROJECT_ROOT, "last_processed_timestamp.txt")
FETCH_INTERVAL_SECONDS = 120  # 2 minutes
MODEL_START_DELAY = 120       # Wait 2 minutes before first modeling
API_KEY = None

# --- Logger Setup ---
load_dotenv(ENV_PATH)
logger = setup_logger("scheduler_task")

# --- First-Time Bootstrap Ingestion ---
def bootstrap_if_needed():
    if not os.path.exists(TIMESTAMP_TRACKER_PATH):
        logger.info("🚀 First-time run: Bootstrap ingestion triggered.")
        try:
            conn = create_connection_from_config()
            ingestor = TimestampBasedNewsIngestion(API_KEY, conn)
            batch_id = ingestor.run_initial_bootstrap()
            if batch_id:
                logger.info(f"✅ Bootstrap complete with batch ID: {batch_id}")
                save_last_timestamp(TIMESTAMP_TRACKER_PATH, datetime.now(timezone.utc).isoformat())
                save_last_batch_id(batch_id)
            else:
                logger.warning("⚠️ Bootstrap did not return a batch ID.")
        except Exception:
            logger.exception("❌ Bootstrap failed.")
    else:
        logger.info("ℹ️ Bootstrap skipped — Timestamp file already exists.")

# --- Fetching News ---
def fetch_news():
    logger.info("📡 Fetching latest news...")
    try:
        conn = create_connection_from_config()
        ingestor = TimestampBasedNewsIngestion(API_KEY, conn)

        last_ts = get_last_timestamp(TIMESTAMP_TRACKER_PATH)
        batch_id = ingestor.fetch_and_store_latest_news(since_timestamp=last_ts)

        if batch_id:
            logger.info(f"✅ News fetched successfully. Batch ID: {batch_id}")
            save_last_timestamp(TIMESTAMP_TRACKER_PATH, datetime.now(timezone.utc).isoformat())
            save_last_batch_id(batch_id)
        else:
            logger.info("📭 No new articles available since last fetch.")
    except Exception:
        logger.exception("❌ Error occurred while fetching news.")

# --- Run Topic Modeling ---
def run_modeling():
    logger.info("🧠 Starting topic modeling...")
    try:
        batch_id = get_last_batch_id()
        if batch_id:
            result = run_topic_pipeline(batch_id=batch_id)
            logger.info(f"✅ Topic modeling completed for batch: {batch_id}")
            return result
        else:
            logger.warning("⚠️ No batch ID found. Skipping modeling.")
            return None
    except Exception:
        logger.exception("❌ Error during topic modeling.")

# --- Periodic Fetch + Model Job ---
def periodic_job():
    logger.info("🔁 Periodic scheduler thread started.")
    start_time = time.time()
    modeling_started = False

    while True:
        logger.info("⏱ Scheduler Tick: Starting cycle...")

        # Step 1: Fetch news articles
        fetch_news()

        # Step 2: Delay modeling only for the first cycle
        elapsed = time.time() - start_time
        if elapsed >= MODEL_START_DELAY:
            modeling_started = True
            run_modeling()
        else:
            logger.info("⏳ Modeling will start after initial delay...")

        # Step 3: Log the event
        os.makedirs(LOG_DIR, exist_ok=True)
        log_entry = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "fetching": "done",
            "modeling": "done" if modeling_started else "not_started"
        }

        try:
            with open(EVENT_LOG_PATH, "a", encoding="utf-8") as f:
                json.dump(log_entry, f)
                f.write("\n")
        except Exception:
            logger.exception("❌ Failed to write event log.")

        # Step 4: Sleep before next cycle
        time.sleep(FETCH_INTERVAL_SECONDS)

# --- Main Entrypoint ---
def main():
    global API_KEY
    logger.info("🕓 Scheduler initializing...")

    try:
        API_KEY = os.getenv("NEWS_API_KEY")
        if not API_KEY:
            raise EnvironmentError("❌ NEWS_API_KEY not set in .env file")

        bootstrap_if_needed()

        thread = threading.Thread(target=periodic_job, daemon=True)
        thread.start()
        thread.join()  # Keep thread alive
    except KeyboardInterrupt:
        logger.warning("🛑 Scheduler manually interrupted.")
    except Exception:
        logger.exception("🔥 Scheduler crashed unexpectedly.")

if __name__ == "__main__":
    main()
