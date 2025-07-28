import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
import json

# --- Page Config ---
st.set_page_config(layout="wide")
st.title("🟡 Model & Pipeline Metrics Dashboard")

# --- Load DB Credentials ---
try:
    db = st.secrets["database"]
    host = db["host"]
    port = db.get("port", 3306)
    user = db["user"]
    password = db["password"]
    database = db["database"]
except KeyError as e:
    st.error(f"❌ Missing database secret key: {e}")
    st.stop()

# --- Debug Info ---
st.write(f"🔌 Connecting to DB at host: `{host}`")

# --- Initialize SQLAlchemy Engine Using URL.create ---
try:
    url = URL.create(
        drivername="mysql+pymysql",
        username=user,
        password=password,
        host=host,
        port=port,
        database=database
    )
    engine = create_engine(url)
except Exception as e:
    st.error(f"❌ Failed to initialize database engine: {e}")
    st.stop()

# --- Load Batch Metrics ---
with st.spinner("📥 Loading batch metrics ..."):
    try:
        df_batches = pd.read_sql(
            "SELECT * FROM batch_metrics ORDER BY batch_start DESC LIMIT 72",
            con=engine
        )
        df_batches['batch_start'] = pd.to_datetime(df_batches['batch_start'])
        df_batches['batch_end'] = pd.to_datetime(df_batches['batch_end'])
    except Exception as e:
        st.error(f"❌ Failed to load data from database: {e}")
        st.stop()

# --- Deduplication Effectiveness ---
st.subheader("📉 Deduplication % per Batch")
fig = px.line(
    df_batches,
    x="batch_start",
    y="deduplication_percent",
    markers=True,
    title="Deduplication Rate Over Time"
)
fig.update_yaxes(ticksuffix="%")
st.plotly_chart(fig, use_container_width=True)

# --- Throughput Metrics ---
st.subheader("📦 Batch Throughput")
fig = px.bar(
    df_batches.sort_values("batch_start"),
    x="batch_start",
    y=["unique_article_count", "raw_article_count"],
    barmode="group",
    labels={"value": "Article Count"},
    title="Articles per Batch (Unique vs. Raw)"
)
st.plotly_chart(fig, use_container_width=True)

# --- Latency Metrics ---
st.subheader("⏱️ Processing Duration per Batch (Seconds)")
fig = px.line(
    df_batches,
    x="batch_start",
    y=["preprocessing_duration_sec", "lda_duration_sec"],
    markers=True,
    labels={"value": "Duration (s)"},
    title="Backend Processing Durations Per Batch"
)
st.plotly_chart(fig, use_container_width=True)

# --- Batch Summary Table ---
st.subheader("📊 Batch Summary Table")
st.dataframe(
    df_batches[
        [
            "batch_id", "batch_start", "batch_end",
            "raw_article_count", "unique_article_count",
            "deduplication_percent", "preprocessing_duration_sec", "lda_duration_sec"
        ]
    ].sort_values("batch_start", ascending=False),
    use_container_width=True,
)

# --- Optional: Health Logs ---
try:
    with open("logs/pipeline_status.json") as f:
        pipeline_status = json.load(f)
    st.subheader("🧠 Health & Error Logs")
    st.json(pipeline_status)
except FileNotFoundError:
    st.info("ℹ️ No `pipeline_status.json` found.")
except json.JSONDecodeError:
    st.warning("⚠️ Found `pipeline_status.json` but failed to parse it.")
except Exception as e:
    st.error(f"❌ Unexpected error while loading pipeline logs: {e}")
