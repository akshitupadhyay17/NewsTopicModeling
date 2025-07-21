import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine

st.set_page_config(layout="wide")
st.title("🟡 Model & Pipeline Metrics Dashboard")

# --- Securely load DB credentials using Streamlit secrets ---
db = st.secrets["database"]
engine = create_engine(
    f"mysql+pymysql://{db['user']}:{db['password']}@{db['host']}:{db['port']}/{db['database']}"
)

# --- Load Batch Metrics and Topic Results ---
with st.spinner("Loading batch metrics ..."):
    df_batches = pd.read_sql(
        "SELECT * FROM batch_metrics ORDER BY batch_start DESC LIMIT 72",
        con=engine
    )
    df_batches['batch_start'] = pd.to_datetime(df_batches['batch_start'])
    df_batches['batch_end'] = pd.to_datetime(df_batches['batch_end'])

# --- Deduplication Effectiveness: Per Batch ---
st.subheader("Deduplication % per Batch")
fig = px.line(
    df_batches,
    x="batch_start",
    y="deduplication_percent",
    markers=True,
    title="Deduplication Rate Over Time"
)
fig.update_yaxes(ticksuffix="%")
st.plotly_chart(fig, use_container_width=True)

# --- Throughput: Unique & Raw Articles per Batch ---
st.subheader("Batch Throughput")
fig = px.bar(
    df_batches.sort_values("batch_start"),
    x="batch_start",
    y=["unique_article_count", "raw_article_count"],
    barmode="group",
    labels={"value": "Article Count"},
    title="Articles per Batch (Unique vs. Raw)"
)
st.plotly_chart(fig, use_container_width=True)

# --- Preprocessing and Modeling Latency ---
st.subheader("Processing Duration per Batch (Seconds)")
fig = px.line(
    df_batches,
    x="batch_start",
    y=["preprocessing_duration_sec", "lda_duration_sec"],
    markers=True,
    labels={"value": "Duration (s)"},
    title="Backend Processing Durations Per Batch"
)
st.plotly_chart(fig, use_container_width=True)

# --- Batch Table Overview ---
st.subheader("Batch Summary Table")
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

# --- Error/Health Logs ---
try:
    import json
    with open("logs/pipeline_status.json") as f:
        pipeline_status = json.load(f)
    st.subheader("Health & Error Logs")
    st.json(pipeline_status)
except Exception:
    st.info("No pipeline_status.json found or could not be loaded.")
