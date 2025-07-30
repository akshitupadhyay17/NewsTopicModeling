import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
import json

st.set_page_config(layout="wide", page_title="⚙️ Model & Pipeline Metrics", page_icon="🛠️")
st.title("⚙️ Model & Pipeline Metrics Dashboard")

# Load DB credentials
try:
    db = st.secrets["database"]
    url = URL.create(
        drivername="mysql+pymysql",
        username=db["user"],
        password=db["password"],
        host=db["host"],
        port=db.get("port", 3306),
        database=db["database"]
    )
    engine = create_engine(url)
except Exception as e:
    st.error(f"Failed DB connection: {e}")
    st.stop()

# Try to read batch metrics
try:
    df_batches = pd.read_sql("SELECT * FROM batch_metrics ORDER BY batch_start DESC LIMIT 72", con=engine)
except:
    df_batches = pd.DataFrame()

if not df_batches.empty:
    df_batches['batch_start'] = pd.to_datetime(df_batches['batch_start'])
    df_batches['batch_end'] = pd.to_datetime(df_batches['batch_end'])
    latest = df_batches.iloc[0]
else:
    latest = {}

# --- KPIs
st.subheader("📌 Overview Metrics")
col1, col2, col3 = st.columns(3)
col1.metric("📰 Raw Articles", f"{latest.get('raw_article_count', '-')}")
col2.metric("🧹 Unique Articles", f"{latest.get('unique_article_count', '-')}")
col3.metric("♻️ Deduplication", f"{round(latest.get('deduplication_percent', 0), 2) if latest else '-'}%")

# --- Charts ---
st.markdown("## 📊 Metrics Visualizations")

with st.container():
    st.subheader("📉 Deduplication % per Batch")
    if not df_batches.empty:
        fig = px.line(df_batches, x="batch_start", y="deduplication_percent", markers=True)
        fig.update_yaxes(ticksuffix="%", range=[0, 100])
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Deduplication graph will appear when data is available.")

with st.container():
    st.subheader("📦 Unique vs Raw Article Count")
    if not df_batches.empty:
        fig = px.bar(df_batches.sort_values("batch_start"), x="batch_start",
                     y=["unique_article_count", "raw_article_count"], barmode="group")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Article count graph will appear when data is available.")

with st.container():
    st.subheader("⏱️ Processing Durations")
    if not df_batches.empty:
        fig = px.line(df_batches, x="batch_start",
                      y=["preprocessing_duration_sec", "lda_duration_sec"], markers=True)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Duration graph will appear when data is available.")

# --- Table
st.subheader("🧾 Batch Summary Table")
if not df_batches.empty:
    st.dataframe(df_batches[[
        "batch_id", "batch_start", "batch_end",
        "raw_article_count", "unique_article_count",
        "deduplication_percent", "preprocessing_duration_sec", "lda_duration_sec"
    ]].sort_values("batch_start", ascending=False), use_container_width=True, height=500)
else:
    st.info("No batch data yet.")

# --- Pipeline Logs
st.markdown("### 🧠 Pipeline Logs")
try:
    with open("logs/pipeline_status.json") as f:
        pipeline_status = json.load(f)
    st.json(pipeline_status)
except FileNotFoundError:
    st.info("ℹ️ pipeline_status.json not found.")
except Exception as e:
    st.error(f"Unexpected error reading pipeline logs: {e}")
