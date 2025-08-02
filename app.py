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
from schedular.schedul_task import (
    start_scheduler, stop_scheduler, is_scheduler_running, 
    get_scheduler_info, load_credentials, fetch_news
)
from utils.file_utils import (
    get_last_batch_id, get_log_stats, get_database_metrics,
    get_scheduler_status
)
from pipeline.fetch_news import TimestampBasedNewsIngestion
from database.sql_connection import create_connection_from_config
from pipeline.pipeline_runner import run_topic_pipeline

# --- Load Env Variables ---
load_dotenv("config/.env")

# --- Initialize Session State ---
if 'last_refresh' not in st.session_state:
    st.session_state.last_refresh = time.time()
if 'auto_refresh' not in st.session_state:
    st.session_state.auto_refresh = False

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

def get_scheduler_display_status():
    """Get scheduler status for display"""
    try:
        scheduler_info = get_scheduler_info()
        is_running = is_scheduler_running()
        
        if is_running:
            return {
                "status": "🟢 RUNNING",
                "cycle_count": scheduler_info.get("cycle_count", 0),
                "last_cycle": scheduler_info.get("last_cycle", "Never"),
                "last_error": scheduler_info.get("last_error")
            }
        else:
            return {
                "status": "🔴 STOPPED",
                "cycle_count": scheduler_info.get("cycle_count", 0),
                "last_cycle": scheduler_info.get("last_cycle", "Never"),
                "last_error": scheduler_info.get("last_error")
            }
    except Exception as e:
        logger.error(f"Error getting scheduler status: {e}")
        return {
            "status": "❌ ERROR",
            "cycle_count": 0,
            "last_cycle": "Unknown",
            "last_error": str(e)
        }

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

# Get current scheduler status
scheduler_status = get_scheduler_display_status()
is_running = is_scheduler_running()

# Ensure is_running is always boolean
is_running = bool(is_running) if is_running is not None else False

# Start/Stop buttons
col1, col2 = st.sidebar.columns(2)

with col1:
    if st.button("🚀 Start", disabled=is_running, use_container_width=True):
        try:
            if start_scheduler():
                st.sidebar.success("✅ Scheduler started!")
                st.session_state.auto_refresh = True
                time.sleep(1)  # Brief pause
                st.rerun()
            else:
                st.sidebar.error("❌ Failed to start scheduler")
        except Exception as e:
            st.sidebar.error(f"❌ Error: {e}")

with col2:
    if st.button("🛑 Stop", disabled=not is_running, use_container_width=True):
        try:
            stop_scheduler()
            st.sidebar.success("✅ Scheduler stopped!")
            st.session_state.auto_refresh = False
            time.sleep(1)  # Brief pause
            st.rerun()
        except Exception as e:
            st.sidebar.error(f"❌ Error: {e}")

# Status display
st.sidebar.write(f"**Status:** {scheduler_status['status']}")
if scheduler_status['cycle_count'] > 0:
    st.sidebar.write(f"**Cycles:** {scheduler_status['cycle_count']}")
if scheduler_status['last_error']:
    st.sidebar.error(f"**Last Error:** {scheduler_status['last_error'][:50]}...")

# Auto-refresh toggle
st.session_state.auto_refresh = st.sidebar.checkbox(
    "🔄 Auto-refresh", 
    value=st.session_state.auto_refresh or is_running
)

# --- Navigation hint ---
st.sidebar.markdown("---")
st.sidebar.markdown("📄 **Dashboard Pages:**")
st.sidebar.markdown("- 📊 [Topic Analysis & Trends](Topic_Analysis_Trends)")
st.sidebar.markdown("- ⚙️ [Model & Pipeline Analysis](Model_Pipeline_Analysis)")
st.sidebar.markdown("- 📈 [Performance & System Overview](Performance_System_Overview)")

# --- Testing Section ---
st.sidebar.subheader("🧪 Testing")

if st.sidebar.button("🔬 Run Complete Flow Test"):
    with st.sidebar:
        with st.spinner("Running tests..."):
            try:
                # Import test function
                from test_complete_flow import test_complete_flow
                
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
    # Get database metrics
    metrics = get_database_metrics()
    
    with col1:
        st.metric("📰 Raw Articles", metrics.get("raw_articles", 0))
    with col2:
        st.metric("🔄 Preprocessed", metrics.get("preprocessed_articles", 0))
    with col3:
        st.metric("🧠 Topic Results", metrics.get("topic_results", 0))
    with col4:
        st.metric("🏷️ Total Topics", metrics.get("total_topics", 0))
    
    # Show connection status
    if metrics.get("connection_status") == "connected":
        st.success("✅ Database connected")
    elif metrics.get("connection_status") == "error":
        st.error(f"❌ Database error: {metrics.get('error', 'Unknown')}")
    else:
        st.warning("⚠️ Database disconnected")

except Exception as e:
    st.error(f"❌ Error loading metrics: {e}")
    # Fallback metrics
    with col1:
        st.metric("📰 Raw Articles", "--")
    with col2:
        st.metric("🔄 Preprocessed", "--")
    with col3:
        st.metric("🧠 Topic Results", "--")
    with col4:
        st.metric("🏷️ Total Topics", "--")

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
                # Load API key first
                api_key = load_credentials()
                if not api_key:
                    st.error("❌ No API key found")
                else:
                    os.environ['NEWS_API_KEY'] = api_key
                    success = fetch_news()
                    if success:
                        st.success("✅ News fetched successfully!")
                        time.sleep(1)
                        st.rerun()
                    else:
                        st.error("❌ Failed to fetch news")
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
        scheduler_info = get_scheduler_display_status()
        st.write("**Scheduler Status:**", scheduler_info['status'])
        st.write("**Scheduler Cycles:**", scheduler_info['cycle_count'])
        st.write("**Auto-refresh:**", "Enabled" if st.session_state.auto_refresh else "Disabled")

# --- Dashboard Quick Links ---
st.subheader("🚀 Quick Access")
col1, col2, col3 = st.columns(3)

with col1:
    if st.button("📊 Topic Analysis & Trends", use_container_width=True):
        st.switch_page("pages/Topic_Analysis_Trends.py")

with col2:
    if st.button("⚙️ Model & Pipeline Analysis", use_container_width=True):
        st.switch_page("pages/Model_Pipeline_Analysis.py")

with col3:
    if st.button("📈 Performance & System Overview", use_container_width=True):
        st.switch_page("pages/Performance_System_Overview.py")

# --- Auto-refresh logic ---
if st.session_state.auto_refresh:
    current_time = time.time()
    if current_time - st.session_state.last_refresh > 5:  # Refresh every 5 seconds
        st.session_state.last_refresh = current_time
        st.rerun()
