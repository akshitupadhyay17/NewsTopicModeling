import streamlit as st
import os
import sys
import subprocess
import json
import logging
import threading
import time
import schedular
from datetime import datetime, timedelta
from dotenv import load_dotenv

# --- Path Fix ---
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# --- Local Imports ---
from log_config import setup_logger
from schedular.schedul_task import bootstrap_if_needed
from utils.file_utils import get_last_batch_id
from pipeline.fetch_news import TimestampBasedNewsIngestion
from database.sql_connection import create_connection_from_config

# --- Load Env Variables ---
load_dotenv("config/.env")

# --- Logger Setup ---
logger = setup_logger("streamlit_app")
logger.info("✅ Streamlit app loaded.")

# --- Scheduler Launcher ---
def launch_scheduler():
    try:
        scheduler_path = os.path.join("scheduler", "schedule_task.py")
        cmd = "tasklist" if os.name == "nt" else "ps aux"
        running = os.popen(cmd).read()

        if "schedule_task.py" not in running:
            subprocess.Popen(
                [sys.executable, scheduler_path],
                cwd=os.path.dirname(os.path.abspath(__file__)),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            logger.info("✅ schedule_task.py launched in background.")
        else:
            logger.info("ℹ️ schedule_task.py already running.")
    except Exception as e:
        logger.exception(f"❌ Failed to start scheduler: {e}")

# --- Streamlit Page Setup ---
st.set_page_config(page_title="📰 News Topic Modeling", layout="wide")
st.title("🧠 News Topic Modeling Dashboard")

# --- Bootstrap (Run only once) ---
if "bootstrap_done" not in st.session_state:
    try:
        bootstrap_if_needed()
        st.session_state.bootstrap_done = True
        logger.info("✅ Bootstrap complete on first load.")
    except Exception as e:
        logger.exception("❌ Bootstrap failed.")
        st.error(f"Bootstrap failed: {e}")

# --- Auto-refresh Every 5 Minutes ---
REFRESH_INTERVAL = timedelta(minutes=5)
now = datetime.now()
if "last_refresh" not in st.session_state:
    st.session_state.last_refresh = now
if now - st.session_state.last_refresh >= REFRESH_INTERVAL:
    st.session_state.last_refresh = now
    st.experimental_rerun()

# --- UI Description ---
st.markdown("""
Welcome to the **News Topic Modeling Interface**!  

This dashboard will:
- ⏱ Run a background scheduler after clicking the pipeline button
- 📥 Fetch news data every 2 minutes
- 🧠 Preprocess and apply topic modeling after the first 2 minutes
- 🧾 Log results and update database + dashboard
""")

# --- Run Pipeline Button ---
st.subheader("🎯 Run Topic Modeling Pipeline Now")
if st.button("🚀 Run Topic Modeling Pipeline Now"):
    if "pipeline_started" not in st.session_state or not st.session_state.pipeline_started:
        with st.spinner("Starting background scheduler..."):
            launch_scheduler()
            st.session_state.pipeline_started = True
            st.success("✅ Scheduler started! Data will be fetched and processed every 2 minutes.")
    else:
        st.info("ℹ️ Scheduler is already running.")

# --- Logs ---
st.subheader("📜 Latest Logs")

log_path = os.path.join("logs", "pipeline.log")
json_path = os.path.join("logs", "pipeline_log.json")

with st.expander("📄 View Last 30 Lines (Text Log)"):
    try:
        if os.path.exists(log_path) and os.path.getsize(log_path) > 0:
            with open(log_path, "r", encoding="utf-8") as f:
                lines = f.readlines()[-30:]
                st.code("".join(lines), language="text")
        else:
            st.info("ℹ️ pipeline.log is empty or missing.")
    except Exception as e:
        st.error(f"❌ Could not load text log: {e}")

with st.expander("🧾 Latest JSON Log Entry"):
    try:
        if os.path.exists(json_path) and os.path.getsize(json_path) > 0:
            with open(json_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
                latest_valid = None
                for line in reversed(lines):
                    try:
                        latest_valid = json.loads(line)
                        break
                    except json.JSONDecodeError:
                        continue
                if latest_valid:
                    st.json(latest_valid)
                else:
                    st.info("⚠️ No valid JSON entries found.")
        else:
            st.info("ℹ️ JSON log file is empty or not found.")
    except Exception as e:
        st.error(f"❌ Error reading JSON log: {e}")
