import os
import sys
import time
import json
import threading
import signal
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
    save_last_batch_id,
    get_scheduler_status,
    save_scheduler_status
)
from pipeline.fetch_news import TimestampBasedNewsIngestion
from pipeline.pipeline_runner import run_topic_pipeline
from database.sql_connection import create_connection_from_config
from pipeline.maintenance import run_full_maintenance
from log_config import setup_logger

# --- Constants ---
ENV_PATH = os.path.join(PROJECT_ROOT, "config", ".env")
SECRETS_PATH = os.path.join(PROJECT_ROOT, ".streamlit", "secrets.toml")
LOG_DIR = os.path.join(PROJECT_ROOT, "logs")
EVENT_LOG_PATH = os.path.join(LOG_DIR, "pipeline_events.json")
TIMESTAMP_TRACKER_PATH = os.path.join(PROJECT_ROOT, "last_processed_timestamp.txt")
FETCH_INTERVAL_SECONDS = 120
MODEL_START_DELAY = 120
MAINTENANCE_INTERVAL_CYCLES = 30

# --- Global State ---
API_KEY = None
cycle_count = 0
last_maintenance_time = None
stop_event = threading.Event()
scheduler_thread = None

# --- Logger ---
logger = setup_logger("scheduler_task")

# --- Secure Credential Loading ---
def load_credentials():
    logger.info("🔍 Loading API credentials...")
    if os.path.exists(ENV_PATH):
        load_dotenv(ENV_PATH)
        api_key = os.getenv("NEWS_API_KEY")
        if api_key:
            logger.info(f"✅ Using NEWS_API_KEY from .env: {api_key[:10]}...")
            return api_key
    try:
        import toml
        if os.path.exists(SECRETS_PATH):
            with open(SECRETS_PATH, 'r') as f:
                secrets = toml.load(f)
                api_key = secrets.get("NEWS_API_KEY")
                if api_key:
                    logger.info(f"✅ Using NEWS_API_KEY from secrets.toml: {api_key[:10]}...")
                    return api_key
    except Exception:
        pass
    logger.error("❌ No valid API key found.")
    return None

# --- First-Time Bootstrap Ingestion ---
def bootstrap_if_needed():
    if not os.path.exists(TIMESTAMP_TRACKER_PATH):
        logger.info("🚀 First-time run: Bootstrap ingestion triggered.")
        try:
            conn = create_connection_from_config()
            ingestor = TimestampBasedNewsIngestion(API_KEY, conn)
            initial_timestamp = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
            save_last_timestamp(TIMESTAMP_TRACKER_PATH, initial_timestamp)
            batch_id = ingestor.run_initial_bootstrap()
            if batch_id:
                logger.info(f"✅ Bootstrap complete with batch ID: {batch_id}")
                save_last_timestamp(TIMESTAMP_TRACKER_PATH, datetime.now(timezone.utc).isoformat())
                save_last_batch_id(batch_id)
        except Exception as e:
            logger.exception(f"❌ Bootstrap failed: {e}")

# --- Fetching News ---
def fetch_news():
    global API_KEY
    logger.info("📡 Fetching latest news...")
    try:
        if not API_KEY:
            API_KEY = load_credentials()
            if not API_KEY:
                return False
        conn = create_connection_from_config()
        ingestor = TimestampBasedNewsIngestion(API_KEY, conn)
        last_ts = get_last_timestamp(TIMESTAMP_TRACKER_PATH)
        batch_id = ingestor.fetch_and_store_latest_news(since_timestamp=last_ts)
        if batch_id:
            logger.info(f"✅ News fetched with batch ID: {batch_id}")
            save_last_timestamp(TIMESTAMP_TRACKER_PATH, datetime.now(timezone.utc).isoformat())
            save_last_batch_id(batch_id)
            return True
        return False
    except Exception as e:
        logger.exception(f"❌ Error fetching news: {e}")
        return False

# --- Run Topic Modeling ---
def run_modeling():
    logger.info("🧠 Starting topic modeling...")
    try:
        batch_id = get_last_batch_id()
        if batch_id:
            result = run_topic_pipeline(batch_id=batch_id)
            if result and result.get("status") == "success":
                logger.info(f"✅ Topic modeling completed for batch: {batch_id}")
                return result
        return None
    except Exception as e:
        logger.exception(f"❌ Error during topic modeling: {e}")
        return None

# --- Maintenance ---
def run_maintenance_cycle():
    global last_maintenance_time
    logger.info("🧹 Running scheduled maintenance...")
    try:
        result = run_full_maintenance(
            n_batches_to_keep=72,
            cleanup_logs=True,
            optimize_db=False
        )
        last_maintenance_time = time.time()
        logger.info(f"✅ Maintenance completed: {result.get('tasks', {})}")
    except Exception as e:
        logger.exception(f"❌ Maintenance failed: {e}")

# --- Event Logging ---
def log_cycle_event(modeling_started, cycle_duration, error=None):
    os.makedirs(LOG_DIR, exist_ok=True)
    log_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "cycle_number": cycle_count,
        "modeling": modeling_started,
        "duration_sec": round(cycle_duration, 2),
        "error": error
    }
    try:
        with open(EVENT_LOG_PATH, "a", encoding="utf-8") as f:
            json.dump(log_entry, f)
            f.write("\n")
    except Exception as e:
        logger.exception(f"❌ Failed to log cycle event: {e}")

# --- Periodic Job ---
def periodic_job():
    global cycle_count
    logger.info("🔁 Scheduler started.")
    
    # Update scheduler status
    save_scheduler_status({
        "running": True,
        "last_cycle": datetime.now().isoformat(),
        "cycle_count": 0,
        "last_error": None,
        "pid": os.getpid()
    })
    
    start_time = time.time()
    while not stop_event.is_set():
        cycle_start = time.time()
        cycle_count += 1
        modeling_started = False
        error_msg = None
        
        try:
            # Update status at start of cycle
            save_scheduler_status({
                "running": True,
                "last_cycle": datetime.now().isoformat(),
                "cycle_count": cycle_count,
                "last_error": None,
                "pid": os.getpid()
            })
            
            news_fetched = fetch_news()
            elapsed = time.time() - start_time
            if news_fetched and (elapsed >= MODEL_START_DELAY or cycle_count == 1):
                modeling_started = True
                run_modeling()
            if cycle_count % MAINTENANCE_INTERVAL_CYCLES == 0:
                run_maintenance_cycle()
            log_cycle_event(modeling_started, time.time() - cycle_start)
            
        except Exception as e:
            error_msg = str(e)
            logger.exception(f"❌ Error in cycle #{cycle_count}: {e}")
            log_cycle_event(modeling_started, 0, error=error_msg)
            
            # Update status with error
            save_scheduler_status({
                "running": True,
                "last_cycle": datetime.now().isoformat(),
                "cycle_count": cycle_count,
                "last_error": error_msg,
                "pid": os.getpid()
            })
        
        # Sleep with interruption check
        sleep_time = max(0, FETCH_INTERVAL_SECONDS - (time.time() - cycle_start))
        for _ in range(int(sleep_time)):
            if stop_event.is_set():
                break
            time.sleep(1)
    
    # Update status when stopped
    save_scheduler_status({
        "running": False,
        "last_cycle": datetime.now().isoformat(),
        "cycle_count": cycle_count,
        "last_error": None,
        "pid": None
    })
    logger.info("🛑 Scheduler stopped.")

# --- Enhanced Start/Stop Interface ---
def start_scheduler_thread():
    global scheduler_thread
    if scheduler_thread and scheduler_thread.is_alive():
        logger.warning("⚠️ Scheduler thread already running")
        return scheduler_thread
    
    scheduler_thread = threading.Thread(target=periodic_job, daemon=True)
    scheduler_thread.start()
    logger.info("✅ Scheduler thread started")
    return scheduler_thread

def start_scheduler():
    global API_KEY, stop_event
    logger.info("🕓 Initializing scheduler...")
    
    # Reset stop event
    stop_event.clear()
    
    # Load API key
    API_KEY = load_credentials()
    if not API_KEY:
        logger.error("❌ Missing NEWS_API_KEY.")
        save_scheduler_status({
            "running": False,
            "last_error": "Missing NEWS_API_KEY",
            "pid": None
        })
        return False
    
    # Test database connection
    try:
        conn = create_connection_from_config()
        with conn.get_connection():
            logger.info("✅ DB connection verified.")
    except Exception as e:
        logger.error(f"❌ DB connection failed: {e}")
        save_scheduler_status({
            "running": False,
            "last_error": f"DB connection failed: {e}",
            "pid": None
        })
        return False
    
    # Bootstrap if needed
    bootstrap_if_needed()
    
    # Start scheduler thread
    return start_scheduler_thread()

def stop_scheduler():
    global scheduler_thread
    logger.info("🛑 Stop event triggered.")
    stop_event.set()
    
    # Wait for thread to finish
    if scheduler_thread and scheduler_thread.is_alive():
        scheduler_thread.join(timeout=5)
    
    # Update status
    save_scheduler_status({
        "running": False,
        "last_cycle": datetime.now().isoformat(),
        "last_error": None,
        "pid": None
    })

def is_scheduler_running():
    """Check if scheduler is currently running"""
    status = get_scheduler_status()
    return status.get("running", False) and scheduler_thread and scheduler_thread.is_alive()

def get_scheduler_info():
    """Get comprehensive scheduler information"""
    status = get_scheduler_status()
    return {
        **status,
        "thread_alive": scheduler_thread.is_alive() if scheduler_thread else False,
        "last_batch_id": get_last_batch_id()
    }

def signal_handler(sig, frame):
    stop_scheduler()
    sys.exit(0)

# --- Standalone runner for testing ---
def main():
    """Main function for standalone scheduler execution"""
    signal.signal(signal.SIGINT, signal_handler)
    
    if start_scheduler():
        logger.info("🚀 Scheduler started successfully")
        try:
            while not stop_event.is_set():
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("🛑 Keyboard interrupt received")
    else:
        logger.error("❌ Failed to start scheduler")
        sys.exit(1)

if __name__ == "__main__":
    main()
