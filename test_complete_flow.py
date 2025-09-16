#!/usr/bin/env python3
"""
Complete flow test to verify the entire pipeline works
This test validates:
1. API credentials loading
2. Database connectivity
3. News fetching functionality
4. Topic modeling pipeline
5. Database updates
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
from utils.file_utils import get_last_batch_id, save_last_batch_id, get_database_metrics
from log_config import setup_logger

logger = setup_logger("test_flow")

def show_system_status():
    """Show current system status before testing"""
    print("🔍 System Status Check:")
    try:
        metrics = get_database_metrics()
        print(f"   🔗 Database: {metrics.get('connection_status', 'unknown')}")
        print(f"   📰 Raw articles: {metrics.get('raw_articles', 0)}")
        print(f"   🔄 Preprocessed: {metrics.get('preprocessed_articles', 0)}")
        print(f"   🧠 Topic results: {metrics.get('topic_results', 0)}")
        print(f"   📊 Last batch: {get_last_batch_id() or 'None'}")
    except Exception as e:
        print(f"   ❌ Error getting status: {e}")
    print()

def test_complete_flow():
    """Test the complete pipeline flow"""
    logger.info("🧪 Starting complete flow test...")
    
    # Show initial system status
    show_system_status()
    
    try:
        # Step 1: Test API credentials
        logger.info("1️⃣ Testing API credentials...")
        api_key = load_credentials()
        if not api_key:
            logger.error("❌ Failed to load API key")
            print("❌ Failed to load API key")
            return False
        logger.info(f"✅ API key loaded: {api_key[:8]}***")
        print(f"✅ API key loaded: {api_key[:8]}***")
        
        # Step 2: Test database connection
        logger.info("2️⃣ Testing database connection...")
        print("2️⃣ Testing database connection...")
        conn = create_connection_from_config()
        with conn.get_connection() as db_conn:
            from sqlalchemy import text
            result = db_conn.execute(text("SELECT 1"))
            test_val = result.fetchone()[0]
        logger.info("✅ Database connection successful")
        print("✅ Database connection successful")
        
        # Step 2.5: Show current database metrics
        logger.info("2.5️⃣ Checking database metrics...")
        print("2.5️⃣ Checking database metrics...")
        metrics = get_database_metrics()
        print(f"   📰 Raw articles: {metrics.get('raw_articles', 0)}")
        print(f"   🔄 Preprocessed: {metrics.get('preprocessed_articles', 0)}")
        print(f"   🧠 Topic results: {metrics.get('topic_results', 0)}")
        print(f"   🏷️ Total topics: {metrics.get('total_topics', 0)}")
        
        # Step 3: Test news fetching
        logger.info("3️⃣ Testing news fetching...")
        print("3️⃣ Testing news fetching...")
        import os
        os.environ['NEWS_API_KEY'] = api_key
        success = fetch_news()
        
        if not success:
            logger.error("❌ Failed to fetch news")
            print("❌ Failed to fetch news")
            return False
        
        batch_id = get_last_batch_id()
        logger.info(f"✅ News fetched successfully, batch: {batch_id}")
        print(f"✅ News fetched successfully, batch: {batch_id}")
        
        # Step 4: Test pipeline processing
        logger.info("4️⃣ Testing pipeline processing...")
        print("4️⃣ Testing pipeline processing...")
        result = run_topic_pipeline(batch_id=batch_id)
        
        if result.get("status") == "success":
            logger.info(f"✅ Pipeline completed successfully: {result}")
            print(f"✅ Pipeline completed successfully!")
            print(f"   📊 Preprocessed: {result.get('preprocessed', 0)} articles")
            print(f"   🧠 Topics: {result.get('topics', 0)} results")
            
            # Show updated metrics
            print("\n📊 Updated database metrics:")
            updated_metrics = get_database_metrics()
            print(f"   📰 Raw articles: {updated_metrics.get('raw_articles', 0)}")
            print(f"   🔄 Preprocessed: {updated_metrics.get('preprocessed_articles', 0)}")
            print(f"   🧠 Topic results: {updated_metrics.get('topic_results', 0)}")
            print(f"   🏷️ Total topics: {updated_metrics.get('total_topics', 0)}")
            
            return True
        else:
            logger.error(f"❌ Pipeline failed: {result}")
            print(f"❌ Pipeline failed: {result.get('error', 'Unknown error')}")
            return False
            
    except Exception as e:
        logger.exception(f"❌ Test failed: {e}")
        print(f"❌ Test failed: {e}")
        return False

if __name__ == "__main__":
    print("🧪 COMPLETE FLOW TEST")
    print("=" * 50)
    
    success = test_complete_flow()
    
    print("\n" + "=" * 50)
    if success:
        print("🎉 COMPLETE FLOW TEST: SUCCESS!")
        print("✅ Your pipeline is working correctly!")
        print("\n🚀 Next steps:")
        print("1. Run: streamlit run app.py")
        print("2. Start the scheduler from the dashboard")
        print("3. Or use: python scheduler_control.py start")
    else:
        print("❌ COMPLETE FLOW TEST: FAILED!")
        print("Check the logs above for errors")
        print("\n🔧 Troubleshooting:")
        print("1. Check database connection: python check_database.py")
        print("2. Verify API key in config/.env or .streamlit/secrets.toml")
        print("3. Check logs in logs/ directory")
