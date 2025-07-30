import streamlit as st
import os
<<<<<<< HEAD
import sys
import subprocess
import json
from datetime import datetime, timedelta

# --- Path Fix ---
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
=======
import logging
import threading
import time
import schedule

from pipeline.fetch_news import TimestampBasedNewsIngestion
from database.sql_connection import create_connection_from_config

# Setup logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3

# --- Local Imports ---
from dotenv import load_dotenv
from log_config import setup_logger
from scheduler.schedul_task import bootstrap_if_needed  # First-time setup
from utils.file_utils import get_last_batch_id  # Correct import

<<<<<<< HEAD
# --- Load Env Variables ---
load_dotenv("config/.env")

# --- Logger Setup ---
logger = setup_logger("streamlit_app")
logger.info("✅ Streamlit app loaded.")

# --- Launch Background Scheduler ---
def launch_scheduler():
=======
def safe_int(val, default=3306):
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
    try:
        scheduler_path = os.path.join("scheduler", "schedule_task.py")
        cmd = "tasklist" if os.name == "nt" else "ps aux"
        running = os.popen(cmd).read()

<<<<<<< HEAD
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

# --- One-Time Bootstrap for DB + Pipeline ---
if "bootstrap_done" not in st.session_state:
    try:
        bootstrap_if_needed()
        st.session_state.bootstrap_done = True
        logger.info("✅ Bootstrap complete on first load.")
    except Exception as e:
        logger.exception("❌ Bootstrap failed.")
        st.error(f"Bootstrap failed: {e}")
=======
def get_secret(key: str, default=None):
    return st.secrets.get(key, os.environ.get(key, default))

def get_db_creds() -> dict:
    db_info = st.secrets.get("database", {})
    if db_info:
        return {
            "host": db_info.get("host", "localhost"),
            "user": db_info.get("user", "root"),
            "password": db_info.get("password", ""),
            "database": db_info.get("database", "topicmodelingdb"),
            "port": safe_int(db_info.get("port", 3306)),
        }
    else:
        return {
            "host": os.environ.get("DB_HOST", "localhost"),
            "user": os.environ.get("DB_USER", "root"),
            "password": os.environ.get("DB_PASSWORD", ""),
            "database": os.environ.get("DB_NAME", "topicmodelingdb"),
            "port": safe_int(os.environ.get("DB_PORT", 3306)),
        }
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3

# --- Auto-refresh Every 5 Minutes ---
REFRESH_INTERVAL = timedelta(minutes=5)
now = datetime.now()
if "last_refresh" not in st.session_state:
    st.session_state.last_refresh = now
if now - st.session_state.last_refresh >= REFRESH_INTERVAL:
    st.session_state.last_refresh = now
    st.experimental_rerun()

# --- Streamlit UI Setup ---
st.set_page_config(page_title="📰 News Topic Modeling", layout="wide")
st.title("🧠 News Topic Modeling Dashboard")

<<<<<<< HEAD
=======
# Load API key & DB creds
api_key = get_secret("NEWS_API_KEY")
db_creds = get_db_creds()

db_host = db_creds.get("host")
db_user = db_creds.get("user")
db_password = db_creds.get("password")
db_database = db_creds.get("database")
db_port = db_creds.get("port")

# Show masked API key for confirmation
key_display = "Not found" if not api_key else "****" + str(api_key)[-5:]
st.caption(f"🔐 API key loaded: {key_display}")

if not api_key:
    st.warning("⚠️ Warning: NEWS_API_KEY is missing. Please set this in Streamlit secrets or environment variables.")

# Display app title & description
st.title("📰 News Topic Modeling & Pipeline Dashboard")
>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
st.markdown("""
Welcome to the **News Topic Modeling Interface**!  

This dashboard will:
- ⏱ Run a background scheduler after clicking the pipeline button
- 📥 Fetch news data every 2 minutes
- 🧠 Preprocess and apply topic modeling after the first 2 minutes
- 🧾 Log results and update database + dashboard
""")

# --- Manual Pipeline Trigger ---
st.subheader("🎯 Run Pipeline Manually")

<<<<<<< HEAD
if st.button("🚀 Run Topic Modeling Pipeline Now"):
    if "pipeline_started" not in st.session_state or not st.session_state.pipeline_started:
        with st.spinner("Starting background scheduler..."):
            launch_scheduler()
            st.session_state.pipeline_started = True
            st.success("✅ Scheduler started! Data will be fetched and processed every 2 minutes.")
    else:
        st.info("ℹ️ Scheduler is already running.")

# --- Display Log Outputs ---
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
=======
# Sidebar: show DB config and connection status
with st.sidebar.expander("⚙️ Debug: DB config and connection status", expanded=True):
    st.write({
        "Host": db_host,
        "User": db_user,
        "Database": db_database,
        "Port": db_port,
    })
    try:
        import mysql.connector
        conn = mysql.connector.connect(
            host=db_host,
            user=db_user,
            password=db_password,
            database=db_database,
            port=db_port,
            connection_timeout=5
        )
        if conn.is_connected():
            st.success("✅ Database connection: Successful")
            conn.close()
        else:
            st.error("❌ Database connection: Failed to connect")
    except Exception as e:
        st.error(f"❌ Error connecting to DB: {e}")
        logger.error(f"Database connection error: {e}")

# --- Background ingestion scheduler implementation ---

def start_ingestion_scheduler():
    def run_scheduler():
        if not api_key:
            logger.error("NEWS_API_KEY missing, ingestion scheduler will not start.")
            return
        
        try:
            conn = create_connection_from_config()
            ingestor = TimestampBasedNewsIngestion(api_key, sql_connection_manager=conn)

            # Run initial bootstrap once on app start
            logger.info("🚀 Starting initial bootstrap ingestion...")
            ingestor.run_initial_bootstrap()
            logger.info("✅ Initial bootstrap ingestion done.")

            # Define ingestion task: fetch & store only
            def ingestion_task():
                try:
                    articles, batch_id = ingestor.fetch_latest_articles()
                    stored = ingestor.store_raw_articles(articles)
                    logger.info(f"Background ingestion: Stored {stored} articles for batch {batch_id}")
                except Exception as e:
                    logger.error(f"Error during scheduled ingestion task: {e}")

            schedule.every(20).minutes.do(ingestion_task)

            # Scheduler loop
            while True:
                schedule.run_pending()
                time.sleep(1)

        except Exception as e:
            logger.error(f"Ingestion scheduler critical error: {e}")

    # Run scheduler in a daemon thread so Streamlit remains responsive
    thread = threading.Thread(target=run_scheduler, daemon=True)
    thread.start()

# Start ingestion scheduler exactly once per Streamlit session
if 'ingestion_started' not in st.session_state:
    start_ingestion_scheduler()
    st.session_state['ingestion_started'] = True
    st.info("🚀 Background news ingestion started")

# -- Placeholder: Add your main dashboard UI / data visualization here --

st.subheader("Welcome to the News Topic Modeling Dashboard")

st.write("""
This dashboard fetches and stores news articles every 20 minutes in the background.
Once data is ingested, you can build pages and visualizations here to explore the articles, batches, and pipeline statuses.
""")

# Optional: Add buttons or info to manually trigger ingestion or show latest counts, if desired.

# Example: Show basics about ingestion status (you can extend with DB queries)

try:
    import mysql.connector
    conn = mysql.connector.connect(
        host=db_host,
        user=db_user,
        password=db_password,
        database=db_database,
        port=db_port,
        connection_timeout=5
    )
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM raw_articles")
    count = cursor.fetchone()[0]
    cursor.close()
    conn.close()
    st.metric("Total Articles Ingested", count)
except Exception as e:
    st.warning(f"Could not fetch articles count from database: {e}")

>>>>>>> 4a34ab0bc8cc6629d17d0b210d886db3e672a4a3
