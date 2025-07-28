import streamlit as st
import os


# Load environment variables from .env if available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Utility function to safely convert values to int
def safe_int(val, default=3306):
    try:
        return int(val)
    except (TypeError, ValueError):
        return default

# Retrieve secret from Streamlit or fallback to env
def get_secret(key: str, default=None):
    return st.secrets.get(key, os.environ.get(key, default))

# Retrieve database credentials from secrets or env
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

# Load API key and DB creds
api_key = get_secret("NEWS_API_KEY")
db_creds = get_db_creds()

# Extract DB details
db_host = db_creds.get("host")
db_user = db_creds.get("user")
db_password = db_creds.get("password")
db_database = db_creds.get("database")
db_port = db_creds.get("port")

# Mask the API key when displaying
key_display = "Not found" if not api_key else "****" + str(api_key)[-5:]
st.caption(f"🔐 API key loaded: {key_display}")

# App title and instructions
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

# Sidebar debug info
with st.sidebar.expander("⚙️ Debug: DB config", expanded=False):
    st.write({
        "host": db_host,
        "user": db_user,
        "database": db_database,
        "port": db_port,
    })
