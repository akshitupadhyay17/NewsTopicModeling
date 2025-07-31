#!/usr/bin/env python3
"""
Complete flow test to verify the entire pipeline works
"""
import os
import sys
import time
from datetime import datetime

# Add project root to path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from schedular.schedul_task import load_credentials, fetch_news, run_modeling
from pipeline.fetch_news import TimestampBasedNewsIngestion
from pipeline.pipeline_runner import run_topic_pipeline
from database.sql_connection import create_connection_from_config
from utils.file_utils import get_last_batch_id, save_last_batch_id
from log_config import setup_logger

logger = setup_logger("test_flow")

def test_complete_flow():
    """Test the complete pipeline flow"""
    logger.info("🧪 Starting complete flow test...")
    
    try:
        # Step 1: Test API credentials
        logger.info("1️⃣ Testing API credentials...")
        api_key = load_credentials()
        if not api_key:
            logger.error("❌ Failed to load API key")
            return False
        logger.info(f"✅ API key loaded: {api_key[:8]}***")
        
        # Step 2: Test database connection
        logger.info("2️⃣ Testing database connection...")
        conn = create_connection_from_config()
        with conn.get_connection() as db_conn:
            from sqlalchemy import text
            result = db_conn.execute(text("SELECT 1"))
            test_val = result.fetchone()[0]
        logger.info("✅ Database connection successful")
        
        # Step 3: Test news fetching
        logger.info("3️⃣ Testing news fetching...")
        ingestor = TimestampBasedNewsIngestion(api_key, conn)
        batch_id = ingestor.fetch_and_store_latest_news()
        
        if not batch_id:
            logger.error("❌ Failed to fetch news")
            return False
        
        logger.info(f"✅ News fetched successfully, batch: {batch_id}")
        save_last_batch_id(batch_id)
        
        # Step 4: Test pipeline processing
        logger.info("4️⃣ Testing pipeline processing...")
        result = run_topic_pipeline(batch_id=batch_id)
        
        if result.get("status") == "success":
            logger.info(f"✅ Pipeline completed successfully: {result}")
            return True
        else:
            logger.error(f"❌ Pipeline failed: {result}")
            return False
            
    except Exception as e:
        logger.exception(f"❌ Test failed: {e}")
        return False

if __name__ == "__main__":
    success = test_complete_flow()
    if success:
        print("\n🎉 COMPLETE FLOW TEST: SUCCESS!")
        print("✅ Your pipeline is working correctly!")
        print("\n🚀 Next steps:")
        print("1. Run: streamlit run app.py")
        print("2. Start the scheduler from the dashboard")
    else:
        print("\n❌ COMPLETE FLOW TEST: FAILED!")
        print("Check the logs above for errors")
