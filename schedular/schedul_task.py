import os
import sys
import time
import json
import threading
import logging
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
import streamlit as st
import signal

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
from pipeline.maintenance import run_full_maintenance
from log_config import setup_logger

# --- Constants ---
ENV_PATH = os.path.join(PROJECT_ROOT, "config", ".env")
LOG_DIR = os.path.join(PROJECT_ROOT, "logs")
EVENT_LOG_PATH = os.path.join(LOG_DIR, "pipeline_events.json")
TIMESTAMP_TRACKER_PATH = os.path.join(PROJECT_ROOT, "last_processed_timestamp.txt")
FETCH_INTERVAL_SECONDS = 120  # 2 minutes
MODEL_START_DELAY = 120       # Wait 2 minutes before first modeling
MAINTENANCE_INTERVAL_CYCLES = 30  # 30 cycles = ~60 minutes
API_KEY = None

# --- Global State ---
cycle_count = 0
last_maintenance_time = None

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
            
            # Set initial timestamp to 24 hours ago for better results
            initial_timestamp = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
            save_last_timestamp(TIMESTAMP_TRACKER_PATH, initial_timestamp)
            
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
            save_last_batch_id(batch_id)  # ✅ Batch ID tracking working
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

# --- Enhanced Periodic Job with Maintenance ---
def periodic_job():
    global cycle_count, last_maintenance_time
    logger.info("🔁 Enhanced periodic scheduler thread started.")
    start_time = time.time()
    modeling_started = False
    last_maintenance_time = time.time()

    while True:
        cycle_start = time.time()
        cycle_count += 1
        logger.info(f"⏱ Scheduler Cycle #{cycle_count}: Starting...")

        try:
            # Step 1: Fetch news articles
            fetch_news()

            # Step 2: Run modeling after initial delay
            elapsed = time.time() - start_time
            if elapsed >= MODEL_START_DELAY:
                modeling_started = True
                run_modeling()
            else:
                remaining = MODEL_START_DELAY - elapsed
                logger.info(f"⏳ Modeling starts in {remaining:.0f} seconds...")

            # Step 3: Periodic maintenance (every 30 cycles = ~60 minutes)
            if cycle_count % MAINTENANCE_INTERVAL_CYCLES == 0:
                run_maintenance_cycle()

            # Step 4: Log cycle completion
            cycle_duration = time.time() - cycle_start
            log_cycle_event(modeling_started, cycle_duration)

        except Exception as e:
            logger.exception(f"❌ Error in cycle #{cycle_count}: {e}")
            log_cycle_event(modeling_started, 0, error=str(e))

        # Step 5: Smart sleep to maintain 2-minute intervals
        elapsed_cycle_time = time.time() - cycle_start
        sleep_time = max(0, FETCH_INTERVAL_SECONDS - elapsed_cycle_time)
        
        if sleep_time > 0:
            logger.info(f"😴 Cycle completed in {elapsed_cycle_time:.1f}s, sleeping {sleep_time:.1f}s")
            time.sleep(sleep_time)
        else:
            logger.warning(f"⚠️ Cycle took {elapsed_cycle_time:.1f}s (longer than {FETCH_INTERVAL_SECONDS}s interval)")

def run_maintenance_cycle():
    """Run database maintenance every 30 cycles"""
    global last_maintenance_time
    logger.info("🧹 Running scheduled maintenance...")
    
    try:
        # Run maintenance with conservative settings for production
        maintenance_result = run_full_maintenance(
            n_batches_to_keep=72,  # Keep 24 hours of data (72 * 2min cycles)
            cleanup_logs=True,
            optimize_db=False  # Skip optimization during regular cycles
        )
        
        last_maintenance_time = time.time()
        logger.info(f"✅ Maintenance completed: {maintenance_result.get('tasks', {})}")
        
    except Exception as e:
        logger.exception(f"❌ Maintenance failed: {e}")

def log_cycle_event(modeling_started: bool, cycle_duration: float, error: str = None):
    """Enhanced event logging with performance metrics"""
    os.makedirs(LOG_DIR, exist_ok=True)
    
    log_entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cycle_number": cycle_count,
        "fetching": "done" if not error else "failed",
        "modeling": "done" if modeling_started and not error else ("not_started" if not modeling_started else "failed"),
        "cycle_duration_sec": round(cycle_duration, 2),
        "error": error
    }

    try:
        with open(EVENT_LOG_PATH, "a", encoding="utf-8") as f:
            json.dump(log_entry, f)
            f.write("\n")
    except Exception as e:
        logger.exception(f"❌ Failed to write event log: {e}")

# --- Enhanced Environment Setup ---
def load_credentials():
    """Load credentials from Streamlit secrets or .env fallback"""
    try:
        # Try Streamlit secrets first (for deployment)
        api_key = st.secrets.get("NEWS_API_KEY")
        if api_key:
            logger.info("✅ Using NEWS_API_KEY from Streamlit secrets")
            return api_key
    except:
        pass
    
    # Fallback to .env file
    load_dotenv(ENV_PATH)
    api_key = os.getenv("NEWS_API_KEY")
    if api_key:
        logger.info("✅ Using NEWS_API_KEY from .env file")
        return api_key
    
    raise EnvironmentError("❌ NEWS_API_KEY not found in secrets.toml or .env")

# --- Signal Handler ---
def signal_handler(sig, frame):
    logger.info("🛑 Scheduler stopping...")
    sys.exit(0)

# --- Enhanced Main Function ---
def main():
    global API_KEY
    logger.info("🕓 Enhanced scheduler initializing...")
    
    # Setup signal handler for Ctrl+C
    signal.signal(signal.SIGINT, signal_handler)
    
    try:
        # Load API key from secrets
        API_KEY = load_credentials()
        
        # Test database connection using secrets
        try:
            conn = create_connection_from_config()
            with conn.get_connection():
                logger.info("✅ Database connection verified")
        except Exception as e:
            logger.error(f"❌ Database connection failed: {e}")
            raise

        # Bootstrap if needed
        bootstrap_if_needed()

        # Start scheduler thread
        logger.info(f"🚀 Starting scheduler with {FETCH_INTERVAL_SECONDS}s intervals")
        thread = threading.Thread(target=periodic_job, daemon=True)
        thread.start()
        
        # Keep main thread alive with better handling
        try:
            while thread.is_alive():
                thread.join(timeout=10)
        except KeyboardInterrupt:
            logger.info("� Received interrupt signal")
            sys.exit(0)
            
    except Exception as e:
        logger.exception(f"❌ Scheduler failed to start: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
