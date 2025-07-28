import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

st.set_page_config(layout="wide")
st.title("🟢 Topic Analysis & Trends Dashboard")

# --- Load Database Credentials ---
try:
    db = st.secrets["database"]
    host = db["host"]
    port = db.get("port", 3306)
    user = db["user"]
    password = db["password"]
    database = db["database"]
except KeyError as e:
    st.error(f"❌ Missing key in database secrets: {e}")
    st.stop()

# --- Initialize SQLAlchemy Engine Safely ---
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
    st.error(f"❌ Database connection error: {e}")
    st.stop()

# --- Data Loading ---
with st.spinner("Loading topic modeling data..."):
    try:
        query_topics = (
            "SELECT tr.*, t.topic_label FROM topic_results tr "
            "JOIN topics t ON tr.topic_id = t.topic_id "
            "ORDER BY classification_timestamp DESC LIMIT 1000"
        )
        df_topics = pd.read_sql(query_topics, con=engine)

        query_batches = "SELECT * FROM batch_metrics ORDER BY batch_start DESC LIMIT 72"
        df_batches = pd.read_sql(query_batches, con=engine)
    except Exception as e:
        st.error(f"Error loading data: {e}")
        st.stop()

if df_batches.empty or df_topics.empty:
    st.warning("No data available for display.")
    st.stop()

# --- Key Metrics ---
latest_batch = df_batches.iloc[0]
with st.container():
    st.subheader("Latest Batch Metrics")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Deduplication Rate", f"{100 * latest_batch['deduplication_percent']:.2f}%")
    col2.metric("Unique Articles", int(latest_batch['unique_article_count']))
    col3.metric("Raw Articles", int(latest_batch['raw_article_count']))
    col4.metric("Topics Found", df_topics['topic_id'].nunique())

# --- Topic Prevalence Over Time ---
st.subheader("Topic Prevalence Over Time")
df_topics['classification_timestamp'] = pd.to_datetime(df_topics['classification_timestamp'])
df_topics['hour'] = df_topics['classification_timestamp'].dt.floor('H')

grouped = (
    df_topics.groupby(['hour', 'topic_label'])
    .size()
    .reset_index(name='article_count')
)

fig = px.line(
    grouped,
    x='hour',
    y='article_count',
    color='topic_label',
    title='Articles per Topic Over Time',
    markers=True
)
st.plotly_chart(fig, use_container_width=True)

# --- Topic Distribution Bar (Latest Batch) ---
st.subheader("Topic Distribution (Latest Batch)")
latest_batch_id = latest_batch['batch_id']
df_batch_topics = df_topics[df_topics['batch_id'] == latest_batch_id]
counts = df_batch_topics['topic_label'].value_counts().reset_index()
counts.columns = ['topic_label', 'article_count']
st.bar_chart(counts.set_index('topic_label'))

# --- Top Words per Topic ---
st.subheader("Top Keywords Per Topic")
selected_topic = st.selectbox(
    "Select a topic:", counts['topic_label'].tolist()
)

topic_keywords = ""
selected_topic_df = df_batch_topics[df_batch_topics['topic_label'] == selected_topic]
if not selected_topic_df.empty:
    topic_keywords = selected_topic_df.iloc[0].get('topic_keywords', '')
st.write("Top Keywords:", topic_keywords if topic_keywords else "N/A")

# --- Latest Articles Table ---
st.subheader("Recent Articles & Details")
columns_to_show = [
    "article_id", "topic_label", "title", "confidence",
    "classification_timestamp"
]

st.dataframe(
    df_topics[columns_to_show]
    .sort_values("classification_timestamp", ascending=False)
    .head(30),
    use_container_width=True
)
