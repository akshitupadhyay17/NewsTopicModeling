import os
import time
import schedule
import logging
from fetch_news import TimestampBasedNewsIngestion
from sql_connection import create_connection_from_config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# One-time startup routine to ingest first batch
def bootstrap():
    logger.info("✅ Starting application bootstrap phase...")
    api_key = os.getenv("NEWS_API_KEY")
    if not api_key:
        logger.error("❌ NEWS_API_KEY is missing in environment.")
        return

    conn = create_connection_from_config()
    ingestor = TimestampBasedNewsIngestion(api_key, sql_connection_manager=conn)
    ingestor.run_initial_bootstrap()

# Repeated scheduled task every 20 min
def schedule_task():
    logger.info("🕑 Running periodic news ingestion + processing (parallel)...")
    api_key = os.getenv("NEWS_API_KEY")
    if not api_key:
        logger.error("❌ NEWS_API_KEY is missing in environment.")
        return

    conn = create_connection_from_config()
    ingestor = TimestampBasedNewsIngestion(api_key, sql_connection_manager=conn)
    ingestor.run_periodic_cycle_parallel()

if __name__ == "__main__":
    bootstrap()  # Initial fetch only
    schedule.every(20).minutes.do(schedule_task)

    logger.info("📆 Scheduler loop running every 20 minutes...")
    while True:
        schedule.run_pending()
        time.sleep(1)
        logger.info("⏳ Waiting for next scheduled task...")    