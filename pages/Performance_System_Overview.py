import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from database.sql_connection import create_connection_from_config

st.set_page_config(page_title="Performance & System Overview", page_icon="📊", layout="wide")

@st.cache_data(ttl=30)
def load_system_performance_data():
    """Load comprehensive system and performance data"""
    conn = create_connection_from_config()
    
    with conn.get_connection() as db_conn:
        # System Overview Stats
        system_query = """
        SELECT 
            COUNT(DISTINCT ra.batch_id) as total_batches,
            COUNT(ra.article_id) as total_articles,
            COUNT(pa.article_id) as processed_articles,
            COUNT(tr.article_id) as classified_articles,
            COUNT(DISTINCT tr.topic_id) as active_topics
        FROM raw_articles ra
        LEFT JOIN preprocessed_articles pa ON ra.article_id = pa.article_id
        LEFT JOIN topic_results tr ON ra.article_id = tr.article_id
        """
        system_df = pd.read_sql(system_query, db_conn)
        
        # Performance Metrics
        performance_query = """
        SELECT batch_id, batch_start, batch_end,
               raw_article_count, unique_article_count,
               preprocessing_duration_sec, lda_duration_sec,
               deduplication_percent,
               TIMESTAMPDIFF(SECOND, batch_start, batch_end) as total_duration
        FROM batch_metrics 
        WHERE batch_start >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        AND batch_end IS NOT NULL
        ORDER BY batch_start DESC
        """
        performance_df = pd.read_sql(performance_query, db_conn)
        
        # Error Analysis
        error_query = """
        SELECT DATE(batch_start) as date,
               COUNT(*) as total_batches,
               SUM(CASE WHEN batch_end IS NULL THEN 1 ELSE 0 END) as failed_batches
        FROM batch_metrics
        WHERE batch_start >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        GROUP BY DATE(batch_start)
        ORDER BY date DESC
        """
        error_df = pd.read_sql(error_query, db_conn)
        
        # Topic Distribution
        topic_query = """
        SELECT t.topic_label, COUNT(tr.topic_id) as article_count,
               AVG(tr.confidence) as avg_confidence
        FROM topics t
        LEFT JOIN topic_results tr ON t.topic_id = tr.topic_id
        WHERE tr.classification_timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY) 
           OR tr.classification_timestamp IS NULL
        GROUP BY t.topic_id, t.topic_label
        ORDER BY article_count DESC
        """
        topic_df = pd.read_sql(topic_query, db_conn)
        
        # Recent Batches
        recent_query = """
        SELECT batch_id, batch_start, batch_end, 
               raw_article_count, unique_article_count,
               preprocessing_duration_sec, lda_duration_sec,
               deduplication_percent
        FROM batch_metrics 
        WHERE batch_start >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        ORDER BY batch_start DESC
        LIMIT 10
        """
        recent_df = pd.read_sql(recent_query, db_conn)
        
        # Model Quality Metrics
        quality_query = """
        SELECT 
            COUNT(*) as total_classifications,
            AVG(confidence) as avg_confidence,
            MIN(confidence) as min_confidence,
            MAX(confidence) as max_confidence,
            COUNT(DISTINCT topic_id) as unique_topics,
            SUM(CASE WHEN confidence >= 0.7 THEN 1 ELSE 0 END) as high_confidence,
            SUM(CASE WHEN confidence < 0.3 THEN 1 ELSE 0 END) as low_confidence
        FROM topic_results 
        WHERE classification_timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        """
        quality_df = pd.read_sql(quality_query, db_conn)
        
        return system_df, performance_df, error_df, topic_df, recent_df, quality_df

# Load data
try:
    system_df, performance_df, error_df, topic_df, recent_df, quality_df = load_system_performance_data()
    data_loaded = True
except Exception as e:
    st.error(f"❌ Error loading data: {e}")
    data_loaded = False

st.title("📊 Performance & System Overview")

if data_loaded:
    # === SYSTEM OVERVIEW SECTION ===
    st.header("🏠 System Overview")
    
    if not system_df.empty:
        col1, col2, col3, col4, col5 = st.columns(5)
        
        with col1:
            st.metric("📦 Total Batches", system_df.iloc[0]['total_batches'])
        with col2:
            st.metric("📰 Total Articles", f"{system_df.iloc[0]['total_articles']:,}")
        with col3:
            st.metric("🔄 Processed", f"{system_df.iloc[0]['processed_articles']:,}")
        with col4:
            st.metric("🧠 Classified", f"{system_df.iloc[0]['classified_articles']:,}")
        with col5:
            st.metric("🏷️ Active Topics", system_df.iloc[0]['active_topics'])

    # === PERFORMANCE METRICS SECTION ===
    st.header("⚡ Performance Metrics")
    
    if not performance_df.empty:
        col1, col2, col3, col4 = st.columns(4)
        
        avg_preprocessing = performance_df['preprocessing_duration_sec'].fillna(0).infer_objects(copy=False).mean()
        avg_modeling = performance_df['lda_duration_sec'].fillna(0).infer_objects(copy=False).mean()
        avg_throughput = performance_df['unique_article_count'].mean()
        avg_dedup = performance_df['deduplication_percent'].fillna(0).infer_objects(copy=False).mean()
        
        with col1:
            st.metric("⏱️ Avg Preprocessing", f"{avg_preprocessing:.1f}s")
        with col2:
            st.metric("🧠 Avg Modeling", f"{avg_modeling:.1f}s")
        with col3:
            st.metric("📊 Avg Throughput", f"{avg_throughput:.0f} articles")
        with col4:
            st.metric("🔄 Avg Deduplication", f"{avg_dedup:.1f}%")

    # === PROCESSING TRENDS ===
    st.header("📈 Processing Trends")
    
    if not performance_df.empty:
        col1, col2 = st.columns(2)
        
        with col1:
            performance_df['batch_start'] = pd.to_datetime(performance_df['batch_start'])
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=performance_df['batch_start'], 
                                   y=performance_df['preprocessing_duration_sec'].fillna(0).infer_objects(copy=False),
                                   mode='lines+markers', name='Preprocessing'))
            fig.add_trace(go.Scatter(x=performance_df['batch_start'], 
                                   y=performance_df['lda_duration_sec'].fillna(0).infer_objects(copy=False),
                                   mode='lines+markers', name='Topic Modeling'))
            fig.update_layout(title="Processing Duration Over Time", height=350,
                            yaxis_title="Duration (seconds)")
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            fig = px.scatter(performance_df, x='unique_article_count', y='total_duration',
                           title="Articles vs Total Processing Time",
                           labels={'total_duration': 'Total Duration (seconds)'})
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)

    # === TOPIC DISTRIBUTION & ERROR ANALYSIS ===
    st.header("🏷️ Topic Distribution & Error Analysis")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if not topic_df.empty and topic_df['article_count'].sum() > 0:
            # Filter out topics with 0 articles
            active_topics = topic_df[topic_df['article_count'] > 0]
            if not active_topics.empty:
                fig = px.pie(active_topics, values='article_count', names='topic_label',
                           title="Topic Distribution (Last 7 Days)")
                fig.update_layout(height=350)
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No active topics in the last 7 days")
        else:
            st.info("No topic data available")
    
    with col2:
        if not error_df.empty:
            error_df['error_rate'] = (error_df['failed_batches'] / error_df['total_batches']) * 100
            
            fig = px.line(error_df, x='date', y='error_rate',
                         title="Daily Error Rate (%)", markers=True)
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No error data available")

    # === MODEL QUALITY METRICS ===
    st.header("🎯 Model Quality Metrics")
    
    if not quality_df.empty and quality_df.iloc[0]['total_classifications'] > 0:
        row = quality_df.iloc[0]
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("📊 Classifications (24h)", f"{int(row['total_classifications']):,}")
        with col2:
            st.metric("🎯 Avg Confidence", f"{row['avg_confidence']:.3f}")
        with col3:
            st.metric("✅ High Confidence", f"{int(row['high_confidence']):,}")
        with col4:
            st.metric("⚠️ Low Confidence", f"{int(row['low_confidence']):,}")
    else:
        st.info("No recent model quality data available")

    # === RECENT PROCESSING ACTIVITY ===
    st.header("🕐 Recent Processing Activity")
    
    if not recent_df.empty:
        col1, col2 = st.columns(2)
        
        with col1:
            recent_df['batch_start'] = pd.to_datetime(recent_df['batch_start'])
            
            fig = px.line(recent_df, x='batch_start', y='raw_article_count',
                         title="Articles per Batch (Last 24h)", markers=True)
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            fig = px.bar(recent_df.head(5), x='batch_id', y='deduplication_percent',
                        title="Deduplication Rate by Batch")
            fig.update_layout(height=300, xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

    # === MODEL INFORMATION ===
    st.header("🤖 Model Information")
    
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

    # === RECENT BATCHES TABLE ===
    st.header("📋 Recent Batches")
    
    if not recent_df.empty:
        display_df = recent_df.copy()
        display_df['batch_start'] = pd.to_datetime(display_df['batch_start']).dt.strftime('%Y-%m-%d %H:%M')
        display_df['batch_end'] = pd.to_datetime(display_df['batch_end'], errors='coerce').dt.strftime('%Y-%m-%d %H:%M')
        display_df['preprocessing_duration_sec'] = display_df['preprocessing_duration_sec'].fillna(0).infer_objects(copy=False).round(1)
        display_df['lda_duration_sec'] = display_df['lda_duration_sec'].fillna(0).infer_objects(copy=False).round(1)
        display_df['deduplication_percent'] = display_df['deduplication_percent'].fillna(0).infer_objects(copy=False).round(1)
        
        st.dataframe(display_df, use_container_width=True, height=300)
    else:
        st.info("No recent batches found")

else:
    st.warning("⚠️ Unable to load system performance data. Please check your database connection.")

# Auto-refresh
if st.button("🔄 Refresh Overview"):
    st.cache_data.clear()
    st.rerun()