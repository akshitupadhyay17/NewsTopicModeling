import streamlit as st

st.set_page_config(
    page_title="News Topic Modeling Dashboard",
    page_icon="📰",
    layout="wide"
)

# --- Access secrets for potential use in this file or sidebar ---
api_key = st.secrets["NEWS_API_KEY"]
db_creds = st.secrets["database"]
db_host = db_creds["host"]
db_user = db_creds["user"]
db_password = db_creds["password"]
db_database = db_creds["database"]
db_port = db_creds["port"]

# Sample: Print API key end (do NOT print sensitive data in production UIs!)
st.caption(f"API key loaded: ****{str(api_key)[-5:]}")  # Just as a connectivity indicator

st.title("📰 News Topic Modeling & Pipeline Dashboard")
st.markdown(
    """
    This multi-page dashboard enables:
    - Real-time topic analysis of ingested news articles
    - Monitoring of model and pipeline health metrics
    - Drill-down into recent batches, deduplication, and trends

    **Use the sidebar to navigate sections.**
    """
)
st.info("Tip: Set a page refresh interval using the Streamlit option bar (top right) for latest batch metrics.")

st.markdown("---")
st.caption("For feedback, feature requests, or documentation, contact your data team. Project: News Topic Modelling Pipeline & Dashboard.")
