import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

# --- Page Config ---
st.set_page_config(layout="wide", page_title="🟢 Topic Trends Dashboard", page_icon="📊")
st.title("📊 Topic Analysis & Trends Dashboard")

# --- Load DB Credentials ---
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

# --- Connect to DB ---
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
    st.error(f"❌ Could not connect to database: {e}")
    st.stop()

# --- Load Data ---
with st.spinner("📥 Fetching topic and batch data..."):
    try:
        query_topics = """
            SELECT tr.*, t.topic_label 
            FROM topic_results tr 
            JOIN topics t ON tr.topic_id = t.topic_id 
            ORDER BY classification_timestamp DESC 
            LIMIT 1000
        """
        df_topics = pd.read_sql(query_topics, con=engine)

        query_batches = "SELECT * FROM batch_metrics ORDER BY batch_start DESC LIMIT 72"
        df_batches = pd.read_sql(query_batches, con=engine)

    except Exception as e:
        st.error(f"❌ Failed to fetch data: {e}")
        df_topics = pd.DataFrame()
        df_batches = pd.DataFrame()

# --- Default Rendering ---
if not df_batches.empty and not df_topics.empty:
    latest_batch = df_batches.iloc[0]
    st.markdown("### 📦 Latest Batch Metrics")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("🔁 Deduplication", f"{100 * latest_batch['deduplication_percent']:.2f}%")
    col2.metric("🧹 Unique Articles", int(latest_batch['unique_article_count']))
    col3.metric("📰 Raw Articles", int(latest_batch['raw_article_count']))
    col4.metric("🏷️ Topics Found", df_topics['topic_id'].nunique())

    st.markdown("---")

    df_topics['classification_timestamp'] = pd.to_datetime(df_topics['classification_timestamp'])
    df_topics['hour'] = df_topics['classification_timestamp'].dt.floor('H')

    # --- Topic Prevalence Over Time ---
    st.subheader("📈 Topic Prevalence Over Time")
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
        title="Trends in Topic Mentions Over Time",
        labels={"article_count": "Articles", "hour": "Hour"},
        markers=True
    )
    fig.update_layout(margin=dict(t=30, b=10, l=10, r=10))
    st.plotly_chart(fig, use_container_width=True)

    # --- Topic Distribution in Latest Batch ---
    st.subheader("📊 Topic Distribution in Latest Batch")
    latest_batch_id = latest_batch['batch_id']
    df_batch_topics = df_topics[df_topics['batch_id'] == latest_batch_id]

    topic_counts = df_batch_topics['topic_label'].value_counts().reset_index()
    topic_counts.columns = ['topic_label', 'article_count']

    fig_bar = px.bar(
        topic_counts,
        x='topic_label',
        y='article_count',
        color='topic_label',
        title="Article Count per Topic (Latest Batch)",
        labels={'article_count': 'Articles', 'topic_label': 'Topic'},
    )
    fig_bar.update_layout(showlegend=False, margin=dict(t=40, b=30, l=10, r=10))
    st.plotly_chart(fig_bar, use_container_width=True)

    # --- Top Keywords Per Topic ---
    st.subheader("📝 Top Keywords Per Topic")
    selected_topic = st.selectbox("Select a topic to view keywords:", topic_counts['topic_label'].tolist())

    selected_topic_df = df_batch_topics[df_batch_topics['topic_label'] == selected_topic]
    topic_keywords = selected_topic_df.iloc[0].get('topic_keywords', '') if not selected_topic_df.empty else ''

    if topic_keywords:
        st.code(topic_keywords, language='text')
    else:
        st.info("No keywords available for this topic.")

    # --- Latest Articles Table ---
    st.subheader("📄 Recent Articles and Classifications")
    columns_to_show = [
        "article_id", "topic_label", "title", "confidence", "classification_timestamp"
    ]
    st.dataframe(
        df_topics[columns_to_show]
        .sort_values("classification_timestamp", ascending=False)
        .head(30),
        use_container_width=True
    )

else:
    st.warning("⚠️ No topic or batch data available yet.")
    st.markdown("Please run `scheduler.py` or check if the pipeline has generated results.")
    st.markdown("---")

    # Empty graph placeholders
    st.subheader("📈 Topic Prevalence Over Time")
    st.info("This chart will appear once topic data is available.")

    st.subheader("📊 Topic Distribution in Latest Batch")
    st.info("Bar chart will populate once batch topics are detected.")

    st.subheader("📝 Top Keywords Per Topic")
    st.info("Dropdown and keywords will show when topic data is processed.")

    st.subheader("📄 Recent Articles and Classifications")
    st.info("The article classification table will appear here.")
