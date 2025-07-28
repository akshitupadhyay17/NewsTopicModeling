import streamlit as st
import os
import logging
import threading
import time
import schedule

from pipeline.fetch_news import TimestampBasedNewsIngestion
from database.sql_connection import create_connection_from_config

# Setup logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables from .env if available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def safe_int(val, default=3306):
    try:
        return int(val)
    except (TypeError, ValueError):
        return default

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

# ------------------ Streamlit App Starts Here ------------------

st.set_page_config(
    page_title="News Topic Modeling Dashboard",
    page_icon="📰",
    layout="wide"
)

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
st.markdown("""
This multi-page dashboard enables:
- Real-time topic analysis of ingested news articles
- Monitoring of model and pipeline health metrics
- Drill-down into recent batches, deduplication, and trends

**Use the sidebar to navigate sections.**
""")

st.info("💡 Tip: Set a page refresh interval using the Streamlit option bar (top right) for latest batch metrics.")
st.markdown("---")
st.caption("📨 For feedback, feature requests, or documentation, contact your data team. Project: *News Topic Modelling Pipeline & Dashboard*.")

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

