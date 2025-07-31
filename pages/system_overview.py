import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from database.sql_connection import create_connection_from_config

st.set_page_config(page_title="System Overview", page_icon="📊", layout="wide")

st.title("📊 System Overview Dashboard")

# Get data
@st.cache_data(ttl=30)
def load_system_data():
    try:
        conn = create_connection_from_config()
        with conn.get_connection() as connection:
            # Batch metrics over time
            batch_query = """
            SELECT batch_id, batch_start, batch_end, 
                   raw_article_count, unique_article_count,
                   preprocessing_duration_sec, lda_duration_sec
            FROM batch_metrics 
            WHERE batch_start >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
            ORDER BY batch_start DESC
            """
            batch_df = pd.read_sql(batch_query, connection)
            
            # Topic distribution
            topic_query = """
            SELECT t.topic_name, COUNT(tr.topic_id) as article_count
            FROM topics t
            LEFT JOIN topic_results tr ON t.topic_id = tr.topic_id
            GROUP BY t.topic_id, t.topic_name
            ORDER BY article_count DESC
            """
            topic_df = pd.read_sql(topic_query, connection)
            
            # Processing stats
            stats_query = """
            SELECT 
                COUNT(DISTINCT ra.batch_id) as total_batches,
                COUNT(ra.article_id) as total_articles,
                COUNT(pa.article_id) as processed_articles,
                COUNT(tr.article_id) as classified_articles
            FROM raw_articles ra
            LEFT JOIN preprocessed_articles pa ON ra.article_id = pa.article_id
            LEFT JOIN topic_results tr ON ra.article_id = tr.article_id
            """
            stats_df = pd.read_sql(stats_query, connection)
            
            return batch_df, topic_df, stats_df
    except Exception as e:
        st.error(f"❌ Error loading data: {e}")
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

batch_df, topic_df, stats_df = load_system_data()

# Key Metrics
if not stats_df.empty:
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("📦 Total Batches", stats_df.iloc[0]['total_batches'])
    with col2:
        st.metric("📰 Total Articles", stats_df.iloc[0]['total_articles'])
    with col3:
        st.metric("🔄 Processed", stats_df.iloc[0]['processed_articles'])
    with col4:
        st.metric("🧠 Classified", stats_df.iloc[0]['classified_articles'])

# Charts
col1, col2 = st.columns(2)

with col1:
    st.subheader("📈 Article Processing Over Time")
    if not batch_df.empty:
        batch_df['batch_start'] = pd.to_datetime(batch_df['batch_start'])
        
        fig = px.line(batch_df, x='batch_start', y='raw_article_count',
                     title="Articles per Batch", markers=True)
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No batch data available")

with col2:
    st.subheader("🏷️ Topic Distribution")
    if not topic_df.empty and topic_df['article_count'].sum() > 0:
        fig = px.pie(topic_df, values='article_count', names='topic_name',
                    title="Articles by Topic")
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No topic data available")

# Processing Performance
st.subheader("⚡ Processing Performance")
if not batch_df.empty:
    col1, col2 = st.columns(2)
    
    with col1:
        if 'preprocessing_duration_sec' in batch_df.columns:
            fig = px.bar(batch_df.head(10), x='batch_id', y='preprocessing_duration_sec',
                        title="Preprocessing Duration (seconds)")
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        if 'lda_duration_sec' in batch_df.columns:
            fig = px.bar(batch_df.head(10), x='batch_id', y='lda_duration_sec',
                        title="Topic Modeling Duration (seconds)")
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)

# Recent Batches Table
st.subheader("📋 Recent Batches")
if not batch_df.empty:
    display_df = batch_df.head(10).copy()
    display_df['batch_start'] = display_df['batch_start'].dt.strftime('%Y-%m-%d %H:%M:%S')
    st.dataframe(display_df, use_container_width=True)
else:
    st.info("No recent batches found")

# Model Information Section
st.subheader("🤖 Model Information")
try:
    from pipeline.topic_modelling import LDATopicModelService
    service = LDATopicModelService()
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Model Type", "Gensim LDA")
    with col2:
        st.metric("Total Topics", len(service.topics))
    with col3:
        st.metric("Dictionary Size", f"{len(service.dictionary):,} words")
        
    # Model details in expander
    with st.expander("📊 Model Details"):
        st.write(f"**Model Path:** {service.model_path}")
        st.write(f"**Topics:** {', '.join(service.topics)}")
        
        # Show sample topic keywords
        if hasattr(service.model, 'show_topics'):
            st.write("**Sample Topic Keywords:**")
            for i in range(min(3, len(service.topics))):
                try:
                    topic_words = service.model.show_topic(i, topn=5)
                    keywords = [word for word, prob in topic_words]
                    st.write(f"- Topic {i}: {', '.join(keywords)}")
                except:
                    st.write(f"- Topic {i}: Unable to load keywords")
                    
except Exception as e:
    st.error(f"Model information unavailable: {e}")
