import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import time
import schedule
import logging
from pipeline.fetch_news import TimestampBasedNewsIngestion
from database.sql_connection import create_connection_from_config
from dotenv import load_dotenv, find_dotenv

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def bootstrap():
    logger.info("✅ Starting application bootstrap phase...")
    load_dotenv(find_dotenv("config/.env"))
    api_key = os.getenv("NEWS_API_KEY")
    if not api_key:
        logger.error("❌ NEWS_API_KEY is missing in environment.")
        return

    try:
        conn = create_connection_from_config()
        ingestor = TimestampBasedNewsIngestion(api_key, sql_connection_manager=conn)
        ingestor.run_initial_bootstrap()
    except Exception as e:
        logger.exception("❌ Bootstrap phase failed:")

def schedule_task():
    logger.info("🕑 Running periodic news ingestion + processing (parallel)...")
    api_key = os.getenv("NEWS_API_KEY")
    if not api_key:
        logger.error("❌ NEWS_API_KEY is missing in environment.")
        return

    try:
        conn = create_connection_from_config()
        ingestor = TimestampBasedNewsIngestion(api_key, sql_connection_manager=conn)
        ingestor.run_periodic_cycle_parallel()
        # Optionally, you could directly call your pipeline runner here after ingestion,
        # e.g., from pipeline.pipeline_runner import run_topic_pipeline; run_topic_pipeline(batch_id=...)
    except Exception as e:
        logger.exception("❌ Periodic ingestion error:")

if __name__ == "__main__":
    # Load .env (ensure this is done if running outside prod/Cloud)
    load_dotenv("config/.env")

    bootstrap()  # Run initial data fill

    schedule.every(20).minutes.do(schedule_task)
    logger.info("📆 Scheduler loop running every 20 minutes...")

    last_log_time = 0
    while True:
        schedule.run_pending()
        # Log waiting message no more often than once per minute
        now = time.time()
        if now - last_log_time > 60:
            logger.info("⏳ Waiting for next scheduled task...")
            last_log_time = now
        time.sleep(1)
