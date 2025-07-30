import streamlit as st
import os
import sys
import subprocess
import json
import logging
import threading
import time
import pandas as pd
from datetime import datetime, timedelta
from dotenv import load_dotenv

# --- Path Fix ---
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# --- Local Imports ---
from log_config import setup_logger
from schedular.schedul_task import bootstrap_if_needed, main as scheduler_main
from utils.file_utils import get_last_batch_id, get_log_stats
from pipeline.fetch_news import TimestampBasedNewsIngestion
from database.sql_connection import create_connection_from_config
from pipeline.pipeline_runner import run_topic_pipeline

# --- Load Env Variables ---
load_dotenv("config/.env")

# --- Logger Setup ---
logger = setup_logger("streamlit_app")

def get_batch_data():
    """Get batch data safely"""
    try:
        conn = create_connection_from_config()
        with conn.get_connection() as connection:
            query = """
            SELECT batch_id, COUNT(*) as article_count, 
                   MIN(ingestion_timestamp) as start_time,
                   MAX(ingestion_timestamp) as end_time
            FROM raw_articles 
            GROUP BY batch_id 
            ORDER BY start_time DESC 
            LIMIT 10
            """
            df = pd.read_sql(query, connection)
            return df
    except Exception as e:
        logger.error(f"Error loading batch data: {e}")
        return pd.DataFrame()

def check_database_status():
    """Check database connection status"""
    try:
        conn = create_connection_from_config()
        if conn.test_connection():
            return "✅ Connected"
        else:
            return "❌ Disconnected"
    except Exception as e:
        logger.error(f"Database connection error: {e}")
        return f"❌ Error: {str(e)[:50]}..."

# --- Page Config ---
st.set_page_config(
    page_title="News Topic Modeling Pipeline",
    page_icon="📰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Sidebar Navigation ---
st.sidebar.title("📰 Pipeline Control")
page = st.sidebar.selectbox(
    "Navigate to:",
    ["Dashboard", "Manual Operations", "System Status", "Logs & Monitoring"]
)

# --- Dashboard Page ---
if page == "Dashboard":
    st.title("📊 News Topic Modeling Dashboard")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        batch_id = get_last_batch_id()
        st.metric("Last Batch ID", batch_id or "None")
    
    with col2:
        db_status = check_database_status()
        st.metric("Database Status", db_status)
    
    with col3:
        st.metric("Scheduler Status", "🔄 Running")
    
    # Recent batches section
    st.subheader("📈 Recent Batches")
    batch_df = get_batch_data()
    
    if not batch_df.empty:
        st.dataframe(batch_df, use_container_width=True)
    else:
        st.info("No batch data available yet. Run the pipeline to generate data.")

# --- Manual Operations Page ---
elif page == "Manual Operations":
    st.title("🔧 Manual Pipeline Operations")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📡 News Ingestion")
        
        if st.button("Fetch Latest News", type="primary"):
            api_key = os.getenv("NEWS_API_KEY")
            if not api_key:
                st.error("❌ NEWS_API_KEY not configured")
            else:
                try:
                    conn = create_connection_from_config()
                    ingestor = TimestampBasedNewsIngestion(api_key, conn)
                    
                    with st.spinner("📡 Fetching latest news..."):
                        articles, batch_id = ingestor.fetch_latest_articles()
                        if articles:
                            count = ingestor.store_raw_articles(articles)
                            st.success(f"✅ Fetched {count} articles in batch {batch_id}")
                        else:
                            st.info("📭 No new articles available")
                            
                except Exception as e:
                    st.error(f"❌ Error: {e}")
    
    with col2:
        st.subheader("🧠 Topic Modeling")
        
        batch_id_input = st.text_input("Batch ID (optional)", placeholder="Leave empty for latest")
        
        if st.button("Run Topic Modeling", type="primary"):
            target_batch = batch_id_input.strip() or get_last_batch_id()
            
            if not target_batch:
                st.error("❌ No batch ID available")
            else:
                try:
                    with st.spinner(f"🧠 Processing batch {target_batch}..."):
                        result = run_topic_pipeline(batch_id=target_batch)
                        
                        if result.get("status") == "success":
                            st.success(f"✅ Completed! Processed {result.get('topics', 0)} topics")
                        else:
                            st.error(f"❌ Failed: {result.get('reason', 'Unknown error')}")
                            
                except Exception as e:
                    st.error(f"❌ Error: {e}")

# --- System Status Page ---
elif page == "System Status":
    st.title("🔍 System Status & Health")
    
    # Database tables status
    st.subheader("📊 Database Tables")
    
    try:
        conn = create_connection_from_config()
        tables = ["raw_articles", "preprocessed_articles", "topic_results", "topics", "batch_metrics"]
        
        table_data = []
        for table in tables:
            info = conn.get_table_info(table)
            if info:
                table_data.append({
                    "Table": table,
                    "Status": "✅ Exists",
                    "Row Count": info["row_count"]
                })
            else:
                table_data.append({
                    "Table": table,
                    "Status": "❌ Missing",
                    "Row Count": 0
                })
        
        st.dataframe(pd.DataFrame(table_data), use_container_width=True)
        
    except Exception as e:
        st.error(f"Error checking database: {e}")
    
    # Log files status
    st.subheader("📝 Log Files")
    
    try:
        log_stats = get_log_stats()
        if log_stats:
            log_data = []
            for filename, stats in log_stats.items():
                log_data.append({
                    "File": filename,
                    "Size (MB)": stats["size_mb"],
                    "Last Modified": stats["modified"]
                })
            st.dataframe(pd.DataFrame(log_data), use_container_width=True)
        else:
            st.info("No log files found")
            
    except Exception as e:
        st.error(f"Error checking logs: {e}")

# --- Logs & Monitoring Page ---
elif page == "Logs & Monitoring":
    st.title("📋 Logs & Monitoring")
    
    # Recent log entries
    st.subheader("📄 Recent Log Entries")
    
    try:
        log_file = "logs/pipeline.log"
        if os.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                recent_lines = lines[-50:]  # Last 50 lines
                
            st.text_area(
                "Recent Logs",
                value=''.join(recent_lines),
                height=400,
                disabled=True
            )
        else:
            st.info("No log file found")
            
    except Exception as e:
        st.error(f"Error reading logs: {e}")
    
    # Pipeline events
    st.subheader("📊 Pipeline Events")
    
    try:
        events_file = "logs/pipeline_events.json"
        if os.path.exists(events_file):
            events = []
            with open(events_file, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        events.append(json.loads(line.strip()))
                    except:
                        continue
            
            if events:
                # Show last 20 events
                recent_events = events[-20:]
                df = pd.DataFrame(recent_events)
                st.dataframe(df, use_container_width=True)
            else:
                st.info("No events logged yet")
        else:
            st.info("No events file found")
            
    except Exception as e:
        st.error(f"Error reading events: {e}")

# --- Footer ---
st.sidebar.markdown("---")
st.sidebar.markdown("🔄 **Auto-refresh**: Enable in browser")
st.sidebar.markdown(f"⏰ **Last updated**: {datetime.now().strftime('%H:%M:%S')}")



# Fix database status check
def check_database_status():
    """Check database connection status"""
    try:
        conn = create_connection_from_config()
        if conn.test_connection():
            return "✅ Connected"
        else:
            return "❌ Disconnected"
    except Exception as e:
        logger.error(f"Database connection error: {e}")
        return f"❌ Error: {str(e)[:50]}..."

