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
from schedular.schedul_task import periodic_job, load_credentials
from utils.file_utils import get_last_batch_id, get_log_stats
from pipeline.fetch_news import TimestampBasedNewsIngestion
from database.sql_connection import create_connection_from_config
from pipeline.pipeline_runner import run_topic_pipeline

# --- Load Env Variables ---
load_dotenv("config/.env")

# --- Global State for Scheduler ---
if 'scheduler_running' not in st.session_state:
    st.session_state.scheduler_running = False
if 'scheduler_thread' not in st.session_state:
    st.session_state.scheduler_thread = None

# Add auto-refresh for dashboard
if st.session_state.scheduler_running:
    time.sleep(2)  # Small delay
    st.rerun()  # Auto-refresh every 2 seconds when scheduler is running

# --- Logger Setup ---
logger = setup_logger("streamlit_app")

def get_batch_data():
    """Get batch data safely"""
    try:
        conn = create_connection_from_config()
        with conn.get_connection() as connection:
            from sqlalchemy import text
            query = text("""
            SELECT batch_id, COUNT(*) as article_count, 
                   MIN(ingestion_timestamp) as start_time,
                   MAX(ingestion_timestamp) as end_time
            FROM raw_articles 
            GROUP BY batch_id 
            ORDER BY start_time DESC 
            LIMIT 10
            """)
            result = connection.execute(query)
            rows = result.fetchall()
            
            # Convert to DataFrame manually
            if rows:
                df = pd.DataFrame(rows, columns=['batch_id', 'article_count', 'start_time', 'end_time'])
                return df
            else:
                return pd.DataFrame()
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
    page_title="Topic Modeling Dashboard",
    page_icon="🧠",
    layout="wide"
)

# --- Sidebar Controls ---
st.sidebar.title("🎛️ System Controls")

# Database Status
st.sidebar.subheader("🗄️ Database Status")
db_status = check_database_status()
st.sidebar.write(db_status)

# Scheduler Control
st.sidebar.subheader("📡 Background Scheduler")

if st.sidebar.button("🚀 Start Scheduler", disabled=st.session_state.scheduler_running):
    try:
        # Start scheduler in background thread
        def run_scheduler():
            import os
            os.environ['NEWS_API_KEY'] = load_credentials()
            periodic_job()
        
        st.session_state.scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
        st.session_state.scheduler_thread.start()
        st.session_state.scheduler_running = True
        st.sidebar.success("✅ Scheduler started!")
        st.rerun()
    except Exception as e:
        st.sidebar.error(f"❌ Failed to start scheduler: {e}")

if st.sidebar.button("🛑 Stop Scheduler", disabled=not st.session_state.scheduler_running):
    st.session_state.scheduler_running = False
    st.session_state.scheduler_thread = None
    st.sidebar.success("✅ Scheduler stopped!")
    st.rerun()

# Status indicator
if st.session_state.scheduler_running:
    st.sidebar.success("🟢 Scheduler: RUNNING")
else:
    st.sidebar.info("🔴 Scheduler: STOPPED")

# --- Navigation hint ---
st.sidebar.markdown("---")
st.sidebar.markdown("📄 **Other Pages:**")
st.sidebar.markdown("- 🤖 Model Analysis")
st.sidebar.markdown("- 📊 Performance Metrics") 
st.sidebar.markdown("- 🏷️ Topic Analysis")
st.sidebar.markdown("- ⚙️ System Overview")

# --- Testing Section ---
st.sidebar.subheader("🧪 Testing")

if st.sidebar.button("🔬 Run Complete Flow Test"):
    with st.sidebar:
        with st.spinner("Running tests..."):
            try:
                # Import test function
                sys.path.append(os.path.join(os.path.dirname(__file__), 'testing'))
                from testing.test_complete_flow import test_complete_flow
                
                # Capture test output
                import io
                from contextlib import redirect_stdout
                
                f = io.StringIO()
                with redirect_stdout(f):
                    result = test_complete_flow()
                
                test_output = f.getvalue()
                
                if result:
                    st.success("✅ All tests passed!")
                else:
                    st.error("❌ Some tests failed!")
                
                # Show detailed results in expander
                with st.expander("📋 Test Details"):
                    st.text(test_output)
                    
            except Exception as e:
                st.error(f"❌ Test failed: {e}")

if st.sidebar.button("⚡ Quick Status Check"):
    with st.sidebar:
        try:
            from testing.quick_status import quick_status
            import io
            from contextlib import redirect_stdout
            
            f = io.StringIO()
            with redirect_stdout(f):
                quick_status()
            
            status_output = f.getvalue()
            
            with st.expander("📊 System Status"):
                st.text(status_output)
                
        except Exception as e:
            st.error(f"❌ Status check failed: {e}")

# --- Model Information ---
st.sidebar.subheader("🤖 Model Information")
try:
    from pipeline.topic_modelling import LDATopicModelService
    service = LDATopicModelService()
    st.sidebar.info(f"**Model Type:** Gensim LDA")
    st.sidebar.info(f"**Topics:** {len(service.topics)}")
    st.sidebar.info(f"**Dictionary Size:** {len(service.dictionary)} words")
except Exception as e:
    st.sidebar.error(f"Model loading error: {e}")

# --- Main Dashboard ---
st.title("🧠 Topic Modeling Dashboard")

# Quick Status Metrics
col1, col2, col3, col4 = st.columns(4)

try:
    from testing.quick_status import quick_status
    import io
    from contextlib import redirect_stdout
    
    f = io.StringIO()
    with redirect_stdout(f):
        quick_status()
    
    status_output = f.getvalue()
    
    # Parse status for metrics
    lines = status_output.split('\n')
    batch_id = "None"
    raw_count = preprocessed_count = topic_results = topics = 0
    
    for line in lines:
        if "Last Batch ID:" in line:
            batch_id = line.split(": ")[1]
        elif "Raw articles:" in line:
            raw_count = int(line.split(": ")[1])
        elif "Preprocessed:" in line:
            preprocessed_count = int(line.split(": ")[1])
        elif "Topic results:" in line:
            topic_results = int(line.split(": ")[1])
        elif "Topics:" in line and "Topic results:" not in line:
            topics = int(line.split(": ")[1])
    
    with col1:
        st.metric("📰 Raw Articles", raw_count)
    with col2:
        st.metric("🔄 Preprocessed", preprocessed_count)
    with col3:
        st.metric("🧠 Topic Results", topic_results)
    with col4:
        st.metric("🏷️ Topics", topics)

except Exception as e:
    st.error(f"❌ Status check failed: {e}")

# --- Recent Batches ---
st.subheader("📊 Recent Batches")
try:
    batch_df = get_batch_data()
    if not batch_df.empty:
        st.dataframe(batch_df, use_container_width=True)
    else:
        st.info("No batch data available")
except Exception as e:
    st.error(f"❌ Error loading batch data: {e}")

# --- Manual Controls ---
st.subheader("🎮 Manual Controls")

col1, col2 = st.columns(2)

with col1:
    st.subheader("📡 News Fetching")
    
    if st.button("Fetch Latest News", type="secondary"):
        try:
            with st.spinner("📡 Fetching news..."):
                from schedular.schedul_task import fetch_news
                fetch_news()
                st.success("✅ News fetched successfully!")
                st.rerun()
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
                        st.rerun()
                    else:
                        st.error(f"❌ Failed: {result.get('reason', 'Unknown error')}")
                        
            except Exception as e:
                st.error(f"❌ Error: {e}")

# --- System Information ---
with st.expander("ℹ️ System Information"):
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**Current Batch ID:**", get_last_batch_id() or "None")
        st.write("**Database Status:**", db_status)
        
    with col2:
        st.write("**Scheduler Status:**", "🟢 Running" if st.session_state.scheduler_running else "🔴 Stopped")
        st.write("**Auto-refresh:**", "Enabled" if st.session_state.scheduler_running else "Disabled")

# --- Auto-refresh when scheduler is running ---
if st.session_state.scheduler_running:
    time.sleep(5)  # Refresh every 5 seconds
    st.rerun()
