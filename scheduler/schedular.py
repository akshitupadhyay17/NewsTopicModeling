import os
import time
import schedule
import logging
from scripts.fetch_news import TimestampBasedNewsIngestion
from database.sql_connection import create_connection_from_config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def bootstrap():
    logger.info("✅ Starting application bootstrap phase...")
    api_key = os.getenv("NEWS_API_KEY")
    if not api_key:
        logger.error("❌ NEWS_API_KEY is missing in environment.")
        return

    try:
        conn = create_connection_from_config()
        ingestor = TimestampBasedNewsIngestion(api_key, sql_connection_manager=conn)
        ingestor.run_initial_bootstrap()
    except Exception as e:
        logger.error(f"❌ Bootstrap phase failed: {e}")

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
    except Exception as e:
        logger.error(f"❌ Periodic ingestion error: {e}")

if __name__ == "__main__":
    bootstrap()  # Initial fetch only
    schedule.every(20).minutes.do(schedule_task)
    logger.info("📆 Scheduler loop running every 20 minutes...")
    last_log_time = 0

    while True:
        schedule.run_pending()
        # Log the waiting message no more often than once every minute
        if time.time() - last_log_time > 60:
            logger.info("⏳ Waiting for next scheduled task...")
            last_log_time = time.time()
        time.sleep(1)
